# Self-hosted LLM on a GPU box, in Terraform

One GPU machine serving a local LLM behind HTTPS:

- an **inference engine**, [vLLM](https://github.com/vllm-project/vllm) or [llama.cpp](https://github.com/ggml-org/llama.cpp)'s server, exposing an OpenAI-compatible API on a private Docker network;
- a **chat web UI** ([Open WebUI](https://github.com/open-webui/open-webui)) connected to that API;
- **Caddy** in front, with a **Let's Encrypt** certificate for the DNS name you choose;
- an **nftables firewall** that opens only SSH (to your networks) and HTTP/HTTPS;
- optionally, the **DNS record**, created through RFC 2136 dynamic updates.

Values in this repository are examples (`example.com`, documentation IP ranges).

```
 Internet ── 80/443 ──▶ nftables (inet llmbox) ──▶ Caddy (host network, TLS, Let's Encrypt)
                                                      │ 127.0.0.1:8080
                                                      ▼
                                            Open WebUI container ──▶ engine:8000/v1 (vLLM or llama.cpp, all GPUs)
                                                 └──── Docker network "llm", never published ────┘
```

## Files

| File | What it declares |
| --- | --- |
| `versions.tf` | Providers: Docker (over SSH), random, DNS |
| `variables.tf` | Every setting, with example defaults |
| `locals.tf` | The command line and environment of each engine |
| `host.tf` | A check that the box has the NVIDIA driver, the NVIDIA Container Toolkit, nftables and sudo |
| `firewall.tf` | The nftables ruleset, applied with an automatic rollback |
| `engine.tf` | The private network, the engine's API key and the engine container |
| `webui.tf` | The chat UI container and its data volume |
| `proxy.tf` | Caddy, its certificate volumes and the rendered Caddyfile |
| `dns.tf` | The A record, when `manage_dns` is true |
| `outputs.tf` | The URL, the DNS record to create, the engine's API key |
| `templates/` | The nftables ruleset, its systemd unit and the Caddyfile |

## How it works

Terraform runs on your workstation and drives the box over SSH. The Docker provider talks to the box's Docker daemon through `ssh://`, and the firewall and host check use SSH provisioners. Terraform orders the steps from the references between resources:

1. **Host check** (`host.tf`): the box has `nvidia-smi`, Docker's `nvidia` runtime, `nft`, and passwordless `sudo`. If anything is missing, it stops with a message naming it.
2. **Engine** (`engine.tf`): runs with every GPU (`gpus = "all"`) and keeps models in `models_dir`.
   - `engine = "vllm"`: `model` is a Hugging Face id such as `org/name`. Best throughput, with full-precision or AWQ/GPTQ weights.
   - `engine = "llamacpp"`: `model` is a GGUF repository with its quantization, such as `org/name-GGUF:Q4_K_M`. It fits bigger models on smaller GPUs.

   It downloads the model on its first start, which takes a while for a large one. Its API listens only on the `llm` Docker network and needs a random key that Terraform generates.
3. **Chat UI** (`webui.tf`): Open WebUI, given the engine's URL and key, with its Ollama connector off.
   - Published on `127.0.0.1:8080` only, so it is never reachable directly from the network.
   - The first account created is the admin. Sign-up is off by default (`webui_signup`); when on, new accounts wait for an admin's approval.
4. **Firewall** (`firewall.tf`), in two steps so a mistake cannot lock you out:
   - `firewall_apply` uploads the rendered ruleset, checks it with `nft -c`, and arms a systemd timer that restores the previous ruleset after `firewall_rollback_seconds`. Then it loads the new one.
   - `firewall_confirm` opens a **new** SSH connection, which can only succeed through the new rules. It then disarms the timer and enables `llmbox-firewall.service`, which loads the ruleset at boot. If it cannot connect, the timer puts the previous rules back and the apply fails.

   The ruleset is one nftables table of its own, `inet llmbox`, so Docker's rules are left alone. Input is dropped by default; open are:
   - SSH from `admin_cidrs`;
   - port 80 to everyone, for the ACME challenge and the redirect to HTTPS;
   - 443 TCP and UDP (HTTP/3) from `web_cidrs`;
   - ICMP (rate-limited), DHCP replies and established connections.

   Rejected packets are logged at a limited rate.
5. **Proxy** (`proxy.tf`): Caddy with host networking, so its ports pass through the host firewall's input chain rather than Docker's forwarding rules, and it sees the client's real address.
   - It gets and renews the certificate for `domain_name` by itself (HTTP-01 challenge), redirects HTTP to HTTPS, and adds HSTS and other security headers.
   - It streams answers token by token (`flush_interval -1`) and carries websockets.
   - Certificates live in a volume, so redeploys never hit Let's Encrypt's rate limits. Set `acme_staging = true` while testing.
   - It starts only after the firewall is confirmed, so port 80 is open when it asks for the certificate.
6. **DNS** (`dns.tf`): with `manage_dns = true`, Terraform creates `domain_name A public_ip` in `dns_zone` through RFC 2136 (BIND, Knot, PowerDNS…), signed with a TSIG key. Otherwise, create the record that the `dns_record` output prints at your DNS host. The name must resolve before Let's Encrypt can issue the certificate; Caddy keeps retrying until it does.

A later `apply` changes only what differs: a new model or engine recreates the engine container, a new name re-renders the Caddyfile, a new network list re-runs the two firewall steps.

## Requirements on the box

- Linux with an NVIDIA GPU and its driver (`nvidia-smi` works).
- Docker, and the NVIDIA Container Toolkit configured for it (`docker info` lists the `nvidia` runtime).
- nftables and systemd.
- An SSH user in the `docker` group, with passwordless `sudo`, whose host key is already in your `known_hosts`.
- Ports 80 and 443 reachable from the Internet at `public_ip`: forward them on your router if the box is behind NAT.

## Use

```
cp site.tfvars site.local.tfvars     # set the real values (git-ignored)
terraform init
terraform apply -var-file=site.local.tfvars
terraform output url
```

Watch the model download with `ssh <box> docker logs -f engine`. The UI lists the model once the engine is up.

## Secrets

The state holds the engine's API key, the UI's session secret, and the Hugging Face token and TSIG secret if you set them. Keep it in an encrypted remote backend (a git-ignored `backend.local.tf`), and keep real values only in `site.local.tfvars`.

## Validation

On every push, the CI ([`validate.yml`](../../.github/workflows/validate.yml)) runs `terraform fmt` and `terraform validate` on this directory. The rendered nftables ruleset was checked with `nft -c` and loaded in a network namespace.
