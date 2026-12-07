# Highly available two-tier app with PostgreSQL HA, in Terraform

The same deployment as [`kube/pg-ha`](../../kube/pg-ha/README.md), declared entirely in Terraform: every Kubernetes object is an HCL resource, with no Kustomize. A stateful API gateway with an admin console sidecar runs on a three-node PostgreSQL cluster with a synchronous standby. The gateway, the console, their images and their settings are placeholders: the patterns are the point.

## Files

| File | What it declares |
| --- | --- |
| `versions.tf` | Terraform and provider versions (Helm, Kubernetes), provider configuration, the backend note |
| `variables.tf` | Every input, with example defaults |
| `locals.tf` | Shared labels, the uid, the key-copy script |
| `namespace.tf` | The namespace, enforcing the `restricted` Pod Security level |
| `postgres.tf` | The CloudNativePG operator (Helm) and the PostgreSQL `Cluster` |
| `config.tf` | Settings ConfigMaps rendered from `config/*.tftpl`, and the key Secrets read from `secrets_dir` |
| `gateway.tf` | The gateway StatefulSet with its console sidecar, the two Services, the PodDisruptionBudget |
| `network.tf` | NetworkPolicies |
| `migrate.tf` | The schema migration Job, created only when `migrate = true` |
| `outputs.tf` | The load balancer address and the database primary address |
| `site.tfvars` | Example values to copy to `site.local.tfvars` |

## How it works

Terraform reads these files and builds a graph of resources from the references between them, so it creates things in the right order without being told. It then compares the graph with what its state says exists, and makes only the changes needed. On a first apply:

1. **Namespace** (`kubernetes_namespace_v1.app`). Everything else references its name, so it comes first.
2. **Operator** (`helm_release.cnpg`): the CloudNativePG Helm chart. Terraform waits until the operator runs.
3. **PostgreSQL** (`kubernetes_manifest.pg`), a `Cluster` object:
   - three instances, one per node;
   - every commit waits for one standby (`synchronous.number: 1`, `dataDurability: required`), so a failover loses no committed write;
   - the `pg-rw` Service always points at the primary.

   The operator creates the database, its role, the `pg-app` Secret (the password) and the `pg-ca` Secret (the CA of the server certificate). Terraform waits until the cluster reports `Ready`, up to 15 minutes.
4. **Settings and keys** (`config.tf`):
   - the settings files are rendered with `templatefile` from this declaration's variables (public name, admin networks, database address);
   - the keys are read from `secrets_dir` with `filebase64` into two Secrets.
5. **Gateway** (`kubernetes_stateful_set_v1.gateway`). It depends on the database, so it starts once PostgreSQL is ready. Terraform waits until every pod is ready (`wait_for_rollout`).
   - **Init container:** copies the keys from the Secret volumes, which are owned by root, into memory volumes owned by uid 999 with mode 0600, because the apps refuse anything else.
   - **The gateway:** terminates TLS on 9443, so clients can pin its certificate. Its probes are `/readyz` (database reachable, schema current), `/healthz` and a startup probe, and a `preStop` pause gives the Service time to drop the pod.
   - **The console:** listens on `127.0.0.1:8090` only. `host_aliases` points the public name at `127.0.0.1`, so the console's admin calls stay inside the pod and the gateway trusts only `127.0.0.1` as a forwarding proxy.
   - **Journal volume:** each pod gets its own from `volume_claim_template`. After a crash the pod restarts on the same volume and replays it.
   - **Restarts on change:** a `checksum/config` annotation hashes the settings and the Secrets' versions, so any change rolls the pods one at a time.
6. **Services:**
   - `gateway` is a LoadBalancer with TCP passthrough and `external_traffic_policy = "Local"`, which keeps the client's address for rate limits and allow lists;
   - `gateway-pods` is headless, for the StatefulSet's pod names.
7. **Disruption budget:** at most one pod down during a node drain.
8. **Network policies:**
   - only 9443 is open on the gateway;
   - only pods labelled `demo/postgres-client` (the gateway and the migration Job), the other PostgreSQL instances and the operator reach PostgreSQL.
9. **Outputs:** `gateway_address`, where to point the DNS name, and `database_primary`.

A later `apply` changes only what differs. `destroy` removes everything it created, but the journal volumes stay: Kubernetes keeps a StatefulSet's volume claims after the StatefulSet is deleted.

## Use

```
mkdir secrets.local.d
head -c 64 /dev/urandom > secrets.local.d/secrets.key
head -c 32 /dev/urandom > secrets.local.d/csrf.key
cp server.crt secrets.local.d/tls.crt
cp server.key secrets.local.d/tls.key
chmod 600 secrets.local.d/*
cp site.tfvars site.local.tfvars          # set the real values

terraform init
terraform apply -var-file=site.local.tfvars -target=helm_release.cnpg   # first time only
terraform apply -var-file=site.local.tfvars
```

The first, targeted apply is there because `kubernetes_manifest` needs the operator's `Cluster` type to exist when it plans. Skip it when the operator is already installed (`install_cnpg = false`).

## Upgrades

- **New image, same schema:** change `gateway_image` and apply. The pods roll one at a time.
- **Schema change:**
  1. Apply with `migrate = true` and the new `gateway_image`. Terraform scales the gateway to 0, waits for the pods to go, then runs the migration Job and waits for it to finish.
  2. Apply again with `migrate = false`. The pods come back on the new image.

## The state holds secrets

The key Secrets are in the state in clear. Keep the state in an encrypted remote backend with restricted access, declared in a git-ignored `backend.local.tf` (an example is in `versions.tf`), never in git.

## Validation

On every push, the CI ([`validate.yml`](../../.github/workflows/validate.yml)) runs `terraform fmt` and `terraform validate` on this directory.
