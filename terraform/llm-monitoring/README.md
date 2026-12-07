# Monitoring a GPU box for LLM training, in Terraform

The observability stack of a single GPU machine that trains or serves models, deployed with Terraform over SSH. It is the companion of [`llm-box`](../llm-box/README.md), and also works on its own.

| What | Tool | Answers |
| --- | --- | --- |
| GPU metrics | NVIDIA **DCGM exporter** | Is the GPU really working? Hot, throttling, out of memory, faulty? |
| Host metrics | Prometheus **node exporter** | Is the CPU starving the GPU? Is the disk filling with checkpoints? |
| Metric storage and alert rules | **Prometheus** | What happened at 3 a.m.? Is anything wrong right now? |
| Alert routing | **Alertmanager** | Who hears about it, grouped and without repeats? |
| Dashboards | **Grafana** | The whole box at a glance, with alerts marked on the graphs |
| Experiment tracking | **MLflow** | Loss, learning rate and eval curves per run, parameters, artifacts, run comparison |

Values in this repository are examples (`example.com`, documentation IP ranges).

```
 training script ──log metrics──▶ MLflow :5000 ──────────────────────────┐
                                                                          │
 GPUs ──▶ DCGM exporter :9400 ─┐                                          │   all on 127.0.0.1
 host ──▶ node exporter :9100 ─┴─▶ Prometheus :9090 ──▶ Grafana :3000     │   of the box
                                        │ alert rules                     │
                                        └──▶ Alertmanager :9093 ──▶ chat webhook
 your workstation ══ ssh -L tunnel ══▶ Grafana, Prometheus, Alertmanager, MLflow
```

## Files

| File | What it declares |
| --- | --- |
| `versions.tf` | Docker provider (over SSH) and random |
| `variables.tf` | Box, retention, alert thresholds, webhook, images |
| `locals.tf` | The loopback ports |
| `exporters.tf` | DCGM exporter (all GPUs) and node exporter |
| `prometheus.tf` | Prometheus with its rendered config and alert rules |
| `alertmanager.tf` | Alertmanager with its rendered routing |
| `grafana.tf` | Grafana with its provisioned data source and dashboard |
| `mlflow.tf` | MLflow tracking server with SQLite and local artifact storage |
| `outputs.tf` | The SSH tunnel command, the URLs, the tracking URI, Grafana's password |
| `templates/` | `prometheus.yml`, the alert rules, `alertmanager.yml`, Grafana provisioning and the dashboard |

## How it works

Terraform drives the box's Docker daemon through `ssh://`. It pulls each image, creates the volumes, and starts each container with its configuration file uploaded into it. A changed setting re-renders the file and recreates only that container.

**Nothing listens on the network.** Every service is bound to `127.0.0.1` on the box: Prometheus, Alertmanager, Grafana and node exporter use host networking, and the DCGM exporter and MLflow publish on loopback only. The firewall therefore needs no change, and none of these UIs, several of which have no login of their own, is exposed. You reach them through the SSH tunnel that the `tunnel` output prints.

**Metrics.**
- The DCGM exporter reads every GPU through NVIDIA's management library. Its fields include:
  - utilisation, memory, power, temperature and SM clock;
  - PCIe traffic;
  - Xid and ECC errors;
  - with `dcgm_profiling_metrics`, tensor-core activity, which needs `SYS_ADMIN` for the profiling counters.

  Tensor-core activity matters because "GPU utilisation 100 %" only means *a* kernel was running; tensor-core activity shows whether the matrix units were actually busy.
- Node exporter reads the host's CPU, memory, disks and network, with the host's filesystems mounted read-only.
- Prometheus scrapes both every `scrape_interval` and keeps the data for `retention`.

**Alert rules** (`templates/alerts.yml.tftpl`), chosen for what goes wrong in a training run:

| Alert | Fires when |
| --- | --- |
| `TrainingStalled` | A GPU holds memory but is under 10 % busy for 15 min: a hung NCCL collective, a stuck data loader, or a dead process that left its memory. Turn it off with `training_stall_alert = false` on a box that only serves inference, where an idle vLLM engine looks the same. |
| `GpuXidError` | The driver reported an Xid fault (memory error, bus error, GPU fallen off the bus) |
| `GpuEccDoubleBitError` | An uncorrectable memory error: results since then may be corrupt |
| `GpuTooHot` | Above `gpu_temp_alert_celsius` for 5 min: the GPU will throttle |
| `GpuMemoryNearlyFull` | Over 97 % for 10 min: the next longer batch may run out of memory |
| `DiskAlmostFull` / `DiskFillingUp` | Under 10 % free, or full within 6 hours at the last hour's rate, on `disk_alert_mountpoints` |
| `HostMemoryLow` | Under 5 % RAM available: the kernel may kill the training process |
| `ExporterDown` | An exporter stopped answering, so its alerts are blind |

**Alertmanager** groups alerts by name, GPU and mount point, and repeats a firing alert every 4 hours. It posts to a Slack-compatible webhook (Slack, Mattermost, Rocket.Chat) when `alert_webhook_url` is set; without one, alerts show in its UI and on the Grafana graphs. A stalled run mutes the memory warning for the same GPU.

**Grafana** starts with Prometheus as its data source and a "GPU box" dashboard, both provisioned from files:
- per GPU, with a selector: utilisation, tensor-core activity, memory, power, temperature, SM clock, PCIe traffic, Xid;
- for the host: CPU, memory, disk space and disk I/O;
- firing alerts drawn as annotations on the graphs.

Sign-up is off, and the admin password is generated by Terraform.

**MLflow** is where a training run reports its own metrics, which no exporter can see: loss, gradient norm, learning rate, throughput, eval scores. It also keeps the run's parameters and artifacts. It stores runs in SQLite and artifacts on a volume, and serves the artifacts itself.

## Use

```
cp site.tfvars site.local.tfvars     # set the real values (git-ignored)
terraform init
terraform apply -var-file=site.local.tfvars
terraform output -raw tunnel         # run the printed command, leave it open
terraform output -raw grafana_admin_password
```

Then open http://localhost:3000 (Grafana), http://localhost:5000 (MLflow), http://localhost:9090 (Prometheus) and http://localhost:9093 (Alertmanager).

**Logging a training run** from a script on the box:

```
export MLFLOW_TRACKING_URI=http://127.0.0.1:5000
export MLFLOW_EXPERIMENT_NAME=my-finetune
```

- Hugging Face Transformers, TRL and Axolotl: `report_to="mlflow"` (or `report_to: mlflow` in the config).
- Plain PyTorch: `mlflow.log_metric("loss", loss, step=step)` in the training loop.

## Requirements on the box

- An NVIDIA driver, Docker, and the NVIDIA Container Toolkit (as for `llm-box`).
- An SSH user in the `docker` group, whose host key is in your `known_hosts`.

## Extending it

- **Inference metrics:** vLLM serves Prometheus metrics at `/metrics` (requests, latency, tokens/s, KV-cache use). Add a scrape job for it once its port is reachable from Prometheus.
- **Several boxes:** run the exporters on each, and point one Prometheus at all of them, through a private network or WireGuard rather than the Internet.
- **Logs:** add Loki and Promtail beside Grafana to search container logs next to the metrics.

## Validation

On every push, the CI ([`validate.yml`](../../.github/workflows/validate.yml)) runs `terraform fmt` and `terraform validate` on this directory, renders the templates with sample values ([`ci/render-monitoring`](../../ci/render-monitoring/main.tf)), and checks them with `promtool check config`, `promtool check rules` and `amtool check-config`.
