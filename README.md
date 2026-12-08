# Portfolio

[![Validate](https://github.com/vincent-abel/portfolio/actions/workflows/validate.yml/badge.svg)](https://github.com/vincent-abel/portfolio/actions/workflows/validate.yml)

Samples by Vincent Abel-Grimalt in three groups: infrastructure (Kubernetes, Terraform, Linux networking, GPU hosts), AI and MLOps (a training pipeline and a scheduled Claude agent), and code (an agent harness in Python). In the deployments, the application images and settings are placeholders; the infrastructure patterns are the point.

## Samples

### Infrastructure

| Sample | Deploys | Tools |
| --- | --- | --- |
| [kube/pg-ha](kube/pg-ha/README.md) | Stateful API gateway with a loopback admin console sidecar on a three-node PostgreSQL HA cluster (synchronous standby, automatic failover), plus a Terraform wrapper | Kubernetes, Kustomize, CloudNativePG, Helm, Terraform |
| [terraform/pg-ha](terraform/pg-ha/README.md) | Same two-tier app and three-node PostgreSQL HA cluster declared as HCL resources with no Kustomize | Terraform, Kubernetes, Helm, CloudNativePG |
| [terraform/llm-box](terraform/llm-box/README.md) | Single-host GPU LLM inference server and chat UI behind HTTPS, with an nftables firewall (auto-rollback) and optional RFC 2136 DNS updates | Terraform, Docker over SSH, vLLM, llama.cpp, Open WebUI, Caddy, nftables |
| [terraform/llm-monitoring](terraform/llm-monitoring/README.md) | Loopback-only GPU and host metrics, alert rules, dashboards, and experiment tracking for a GPU host, reached over an SSH tunnel | Terraform, Docker over SSH, DCGM exporter, node exporter, Prometheus, Alertmanager, Grafana, MLflow |

### AI and MLOps

| Sample | Deploys | Tools |
| --- | --- | --- |
| [mlops](mlops/README.md) | Training pipeline with data validation, MLflow tracking, a model registry with a promotion rule, and the same steps as a Kubeflow pipeline; MLflow server on Postgres and MinIO | Python, scikit-learn, MLflow, Kubeflow Pipelines, Docker Compose |
| [terraform/claude-agents](terraform/claude-agents/README.md) | A scheduled Claude Managed Agent that reviews an infrastructure repository every weekday and posts findings to chat: team workspace with a spend limit, keyless CI through GitHub OIDC, sandbox with an egress allow-list, vaulted token, per-session budget, graded outcome | Terraform, Anthropic provider, Claude Managed Agents, GitHub Actions OIDC |

### Code

| Sample | What it is | Tools |
| --- | --- | --- |
| [agent-harness](agent-harness/README.md) | Coding-agent harness: model loop, approval policy with one typed word per permission level, tools confined to a workspace, SSRF-guarded web fetch, streaming clients for OpenAI-compatible servers and Claude (Python reimplementation of a private project) | Python, Anthropic SDK, OpenAI-compatible API, pytest, mypy |

## CI checks

Every push and pull request runs [.github/workflows/validate.yml](.github/workflows/validate.yml). Nothing is deployed to a cluster or run on GPU hardware; the workflow checks syntax, schemas, and rendered configs:

- All six Terraform directories (`terraform/pg-ha`, `terraform/llm-box`, `terraform/llm-monitoring`, `terraform/claude-agents/team`, `terraform/claude-agents/agent`, `kube/pg-ha/terraform`) run `terraform fmt -check`, `terraform init -backend=false`, and `terraform validate`.
- `kube/pg-ha` builds `overlay.example` with throwaway keys via `kubectl kustomize` and checks the rendered manifests and `maintenance/migrate-job.yaml` in strict mode with `kubeconform` against Kubernetes 1.29 and CloudNativePG schemas.
- `mlops` runs `ruff`, then `pytest`: the pipeline end to end against a temporary MLflow store (promotion of a good model, a weak model kept out, each data rule rejecting a bad batch) and the compilation of the Kubeflow pipeline. `docker compose config` checks the MLflow stack.
- `terraform/llm-monitoring` renders its templates via [ci/render-monitoring](ci/render-monitoring/main.tf) (Prometheus config, alert rules, and Alertmanager with and without a webhook), checks them with `promtool check config`, `promtool check rules`, and `amtool check-config`, and verifies the Grafana dashboard JSON with `jq`.
- `agent-harness` runs `ruff`, `mypy --strict` and `pytest` (69 tests, no network): the agent loop and approval policy, path confinement, edit guards, process timeouts, a streaming client against a loopback server, the Anthropic adapter against a stand-in client, and the web fetch URL checks.

## Conventions

- All committed values are examples (`example.com`, documentation IP ranges).
- Real values go in git-ignored `*.local.*` files and directories (`site.local.tfvars`, `overlay.local.d`, `backend.local.tf`).
- Terraform state holds secrets in plaintext (generated keys, passwords, tokens) and belongs in an encrypted remote backend, never in git.
