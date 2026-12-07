# Portfolio

Infrastructure samples.

- [`kube/pg-ha`](kube/pg-ha/README.md): a highly available two-tier app on Kubernetes with a synchronous PostgreSQL cluster (CloudNativePG), Kustomize and Terraform.
- [`terraform/pg-ha`](terraform/pg-ha/README.md): the same deployment declared entirely in Terraform (Helm and Kubernetes providers), with a migration switch.
- [`terraform/llm-box`](terraform/llm-box/README.md): a self-hosted LLM on one GPU box (vLLM or llama.cpp, Open WebUI, Caddy with Let's Encrypt, nftables with SSH-safe rollback, optional RFC 2136 DNS record).
