# A Claude agent run as infrastructure, in Terraform

A scheduled AI reviewer for an infrastructure repository, declared with the official [Anthropic Terraform provider](https://registry.terraform.io/providers/anthropics/anthropic/latest/docs). Every weekday morning, a Claude Managed Agent:

1. clones the repository;
2. runs linters over it;
3. writes a prioritised report of findings;
4. posts a summary to the team's chat.

The agent, its sandbox, its secrets, its schedule and its spend caps all go through code review, `plan` and `apply`, the same as any other infrastructure.

Values in this repository are examples (`example.com`, zero UUIDs). The provider is in beta (0.1): resource names and arguments may change, so both directories commit their `.terraform.lock.hcl`, and an upgrade happens only when someone runs `terraform init -upgrade`.

```
 ┌─ team/ ── an organization admin, once ───────────────────────────────────────────────┐
 │  workspace "infra" ── monthly spend limit                                            │
 │  service account "infra-agents-ci" ── workspace_developer in "infra" only            │
 │  GitHub OIDC issuer ── federation rule: push to main of one repo → 1 h token         │
 └──────────────────────────────────────────────────────────────────────────────────────┘
                         │ workspace_id
 ┌─ agent/ ── CI, on every push to main, with the 1 h token ────────────────────────────┐
 │  environment: container, linters, egress = package registries + chat API only       │
 │  vault: CHAT_API_TOKEN, substituted at egress, Authorization header, chat host only  │
 │  agent: model, system prompt, tools (web search and fetch off)                       │
 │  deployment: cron weekdays 07:00 ── repo clone ── $5 cap per session ── outcome      │
 └──────────────────────────────────────────────────────────────────────────────────────┘
                         │ each firing
           session ──▶ review ──▶ grader checks it against the rubric ──▶ chat summary
```

## Files

| File | What it declares |
| --- | --- |
| `team/versions.tf` | Provider pinned to the organization, through the admin's `ant` profile |
| `team/workspace.tf` | The team's workspace and its monthly spend limit |
| `team/ci-identity.tf` | CI service account, its workspace role, GitHub OIDC issuer and federation rule |
| `team/outputs.tf` | Workspace, service account and federation rule IDs |
| `agent/versions.tf` | Provider pinned to the organization and the workspace |
| `agent/environment.tf` | The session container: packages and the egress allow-list |
| `agent/vault.tf` | The vault and the chat token credential |
| `agent/agent.tf` | The agent: model, effort, system prompt, tool policy |
| `agent/deployment.tf` | The schedule, repository mount, per-session budget and outcome |
| `agent/prompts/` | System prompt, task, and the rubric the grader applies |

## How it works

**Two configurations, two credentials.** Organization resources need an admin. Agents go into the workspace of whichever credential applies them. So:
- `team/` runs once, from an admin's terminal (`ant auth login --profile admin --scope org:admin`), and creates the workspace.
- `agent/` runs in CI as a service account that only has `workspace_developer` in that one workspace. A leaked CI run can't touch other teams or the organization.

The provider checks on every plan that the credential belongs to the expected organization (and, for `agent/`, to the expected workspace), and stops otherwise.

**No key in CI.** The federation rule accepts GitHub's OIDC token only from a push to `main` of one repository. It matches the repository and owner by numeric ID, so a repository deleted and recreated under the same name doesn't match. The run exchanges that token for a one-hour access token and authenticates through a profile file. That profile file matters: plan and apply each connect, and GitHub's token is accepted only once.

**Secrets never in state.** The chat and GitHub tokens are ephemeral variables passed to write-only arguments (Terraform 1.11+). They go to the API on create, or when their `_version` is raised, and appear in neither the plan nor the state.

**Contained agent.**
- **Network:** the session container reaches the package registries and the chat host, and nothing else. Web search and web fetch are off.
- **Chat token:** it sits in a vault. Inside the container, `$CHAT_API_TOKEN` is a placeholder, replaced on the way out, only in the `Authorization` header and only toward the chat host. An agent misled by text planted in the repository can't print it or send it elsewhere.
- **Repository:** it is a fresh clone in each session. Edits go nowhere, and the agent has no push credential.
- **Approvals:** tools run without asking (`always_allow`), because nobody is there at 07:00. The sandbox and its egress list are the boundary, not approvals.

**Bounded cost.** Two caps, at two levels:
- each session carries a hard budget (`session_budget_usd`, at list price);
- the workspace has a monthly spend limit, above which its requests are refused.

**Graded output.** The session starts with an *outcome*: a task plus a rubric. A separate grader checks the report against the rubric (`prompts/rubric.md`), for example:
- every finding cites a real `path:line`;
- every finding gives a fix;
- false positives are listed apart;
- no secret appears.

The grader sends the report back for another pass, up to three times.

**Versioned agent.** Every change to the prompt, the model or the tools publishes a new agent version. The deployment pins the version from the same apply, so a schedule never runs half-changed instructions.

## Use

The organization admin, once:

```
cd team
cp team.tfvars team.local.tfvars          # real organization and repository IDs (git-ignored)
ant auth login --profile admin --scope org:admin
terraform init
terraform apply -var-file=team.local.tfvars
terraform output                          # workspace_id, service_account_id, federation_rule_id
```

Then from CI, on every push to `main`. The workflow needs `permissions: id-token: write`. It writes the OIDC token to a file and a federation profile naming `federation_rule_id`, `service_account_id`, the organization and that file (see Anthropic's [authentication guide](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/terraform/authentication)), then:

```
cd agent
export ANTHROPIC_PROFILE=ci               # the federation profile; no API key in the job
export TF_VAR_chat_api_token=...          # from the CI secret store
terraform init
terraform apply -var-file=agent.local.tfvars
```

To rotate the chat token: update the secret, raise `chat_api_token_version`, apply.

Deletion protection is on for every resource (the provider's default). `terraform destroy` refuses until it is turned off in the code, through review.

## Validation

On every push, the CI ([`validate.yml`](../../.github/workflows/validate.yml)) runs `terraform fmt -check`, `terraform init -backend=false` and `terraform validate` on both directories, against the provider's schema. Nothing is applied: that needs a Claude organization.
