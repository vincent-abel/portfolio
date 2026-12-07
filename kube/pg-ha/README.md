# Highly available two-tier app on Kubernetes, with PostgreSQL HA

A reference deployment for a stateful API gateway with an admin console, on a three-node PostgreSQL cluster with a synchronous standby and automatic failover. The gateway, the console, their images and their settings are placeholders: the patterns are the point.

| Directory | What |
| --- | --- |
| `base/` | Kustomize manifests with example values |
| `overlay.example/` | The overlay to copy to `overlay.local.d/` (git-ignored) and fill in |
| `maintenance/migrate-job.yaml` | A one-shot schema migration Job |
| `terraform/` | Installs the PostgreSQL operator and applies the overlay |

## Architecture

```
            clients / browsers
                   │  TLS passthrough (L4)
          ┌────────▼─────────┐   Service type LoadBalancer
          │  gateway :9443   │   externalTrafficPolicy: Local
          └───┬──────┬───────┘
     ┌────────┘      │       └────────┐
 ┌───▼────┐     ┌────▼───┐       ┌────▼───┐   StatefulSet, 3 pods
 │gateway │     │gateway │       │gateway │   each: gateway + console on 127.0.0.1
 │console │     │console │       │console │   each: its own journal volume
 └───┬────┘     └────┬───┘       └────┬───┘
     └──────────┬────┴────────────────┘
                │  pg-rw (always the primary), TLS verify-full
     ┌──────────▼──────────┐
     │ PostgreSQL primary  │──▶ standby ┐ every commit waits for one of them
     │                     │──▶ standby ┘ (CloudNativePG, one instance per node)
     └─────────────────────┘
```

### PostgreSQL (`base/postgres.yaml`)

- The CloudNativePG operator runs a `Cluster` of three instances, one per node (required anti-affinity).
- `synchronous.number: 1` with `dataDurability: required`: every commit waits for one standby, so a failover loses no committed write. With no standby up, writes wait rather than risk data loss.
- `pg-rw` always points at the current primary; the application never knows which node that is.
- The operator creates the database, its role, the role's password (`pg-app` Secret) and the CA of the server certificate (`pg-ca` Secret). The gateway checks the server with `verify-full`.

### The gateway (`base/app.yaml`)

- A StatefulSet of three pods sharing one database, so pods have stable names and each gets its own volume from `volumeClaimTemplates`. A pod's local journal survives a crash: Kubernetes restarts the pod on the same volume, and it replays what was not yet in the database.
- The LoadBalancer Service passes TCP through: the gateway terminates TLS itself, so clients can pin its certificate. `externalTrafficPolicy: Local` keeps the client's real address for rate limits and allow lists.
- Traffic goes only to ready pods (`/readyz`: database reachable, schema current); `/healthz` is the liveness check; a `preStop` pause lets the endpoints drop a pod before it stops.
- A PodDisruptionBudget lets a node drain stop one pod at a time; topology spread puts the pods on different nodes.

### The console, a sidecar on loopback

- Each gateway pod also runs the admin console, listening on `127.0.0.1:8090` only. Browsers reach it through the gateway's `/console` route.
- The console calls the gateway's admin API back inside the pod: `hostAliases` resolves the gateway's public name to `127.0.0.1`, so the TLS certificate check still passes and the gateway trusts only `127.0.0.1` as a forwarding proxy, instead of the whole pod network.
- The replicas share one CSRF key file, so a form rendered by one pod is accepted by another.

### Secrets and hardening

- The apps refuse key files that are not owned by their own account with mode 0600, and Secret volumes are owned by root: an init container copies them into a memory-backed `emptyDir` with the right owner and mode.
- Non-root (uid 999), read-only root filesystem, every capability dropped, no privilege escalation, `RuntimeDefault` seccomp, `/tmp` in memory, and the namespace enforces the `restricted` Pod Security level.
- NetworkPolicies: only port 9443 is open on the gateway pods; only the gateway, its migration Job and the operator reach PostgreSQL.

## Install

Requirements: Kubernetes 1.29+, a LoadBalancer implementation, a default StorageClass, a NetworkPolicy-enforcing CNI, and the CloudNativePG operator 1.25+ (or let Terraform install it).

```
cp -r overlay.example overlay.local.d
cp base/config/gateway.json base/config/console.json overlay.local.d/
head -c 64 /dev/urandom > overlay.local.d/secrets.key
head -c 32 /dev/urandom > overlay.local.d/csrf.key
cp server.crt overlay.local.d/tls.crt
cp server.key overlay.local.d/tls.key
chmod 600 overlay.local.d/*.key
```

Set the images, the public name, the PostgreSQL image and volume size in `overlay.local.d/kustomization.yaml`, and your values in the two settings files. Then:

```
kubectl apply -k overlay.local.d
kubectl -n demo wait cluster/pg --for=condition=Ready --timeout=10m
kubectl -n demo rollout status statefulset/gateway
```

**Schema migration:** scale the StatefulSet to 0, run `maintenance/migrate-job.yaml` with the new image, then apply the new tags and scale back to 3.

## Terraform

`terraform/` deploys the same overlay on an existing cluster, so the Kustomize files stay the single source of the manifests:

1. `helm_release.cnpg` installs the CloudNativePG operator from its Helm chart and waits for it.
2. `data.kustomization_build.suite` renders `../overlay.local.d`, like `kubectl kustomize`.
3. `kustomization_resource.p0`, `p1` and `p2` apply the rendered objects in priority order: namespaces and CRDs, then everything else (waiting for readiness), then webhook configurations.
4. The `gateway_address` output prints the load balancer address.

```
cd terraform
cp site.tfvars site.local.tfvars     # real values, git-ignored
terraform init
terraform apply -var-file=site.local.tfvars
```

The state holds the generated Secrets in clear: keep it in an encrypted remote backend (`backend.local.tf`), never in git. If the first plan fails because the `Cluster` kind is unknown, apply `-target=helm_release.cnpg` first.

## Validation

On every push, the CI ([`validate.yml`](../../.github/workflows/validate.yml)) builds the example overlay with throwaway keys and checks every object against the Kubernetes and CloudNativePG schemas with kubeconform, and runs `terraform fmt` and `terraform validate` on `terraform/`.
