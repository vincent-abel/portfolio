# Mockup values. Copy to agent.local.tfvars (git-ignored) and set the real ones. The tokens are
# not in this file: CI passes them as TF_VAR_chat_api_token and TF_VAR_github_token.
#   terraform apply -var-file=agent.local.tfvars
organization_id   = "00000000-0000-0000-0000-000000000000"
workspace_id      = "wrkspc_01EXAMPLE"
repository_url    = "https://github.com/example-org/infrastructure"
repository_branch = "main"
chat_api_host     = "chat.example.com"
chat_channel      = "infra-review"
schedule = {
  cron     = "0 7 * * 1-5"
  timezone = "Europe/Paris"
}
session_budget_usd = 5
