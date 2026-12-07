# ---- The box ----------------------------------------------------------------------------------

variable "ssh_host" {
  description = "Address of the GPU box."
  type        = string
  default     = "192.0.2.10"
}

variable "ssh_port" {
  type    = number
  default = 22
}

variable "ssh_user" {
  description = "SSH user, in the docker group."
  type        = string
  default     = "deploy"
}

variable "box_name" {
  description = "Name of the box in metric labels and alerts."
  type        = string
  default     = "gpu-box-1"
}

# ---- Metrics and alerts -----------------------------------------------------------------------

variable "scrape_interval" {
  description = "How often Prometheus reads the exporters."
  type        = string
  default     = "15s"
}

variable "retention" {
  description = "How long Prometheus keeps metrics."
  type        = string
  default     = "30d"
}

variable "dcgm_profiling_metrics" {
  description = "true gives the DCGM exporter SYS_ADMIN, needed for tensor-core and SM activity (the best measure of real training work); false keeps basic GPU metrics only."
  type        = bool
  default     = true
}

variable "training_stall_alert" {
  description = "Alert when a GPU holds memory but stays idle for 15 minutes (a hung run). Set false on a box that only serves inference: an idle vLLM engine looks exactly like that."
  type        = bool
  default     = true
}

variable "gpu_temp_alert_celsius" {
  description = "GPU temperature that raises an alert."
  type        = number
  default     = 85
}

variable "disk_alert_mountpoints" {
  description = "Mount points (as the host sees them) whose free space is watched: checkpoints and models fill disks fast."
  type        = list(string)
  default     = ["/", "/srv"]
}

variable "alert_webhook_url" {
  description = "Slack-compatible incoming webhook (Slack, Mattermost, Rocket.Chat) for alerts; empty: alerts only show in Alertmanager and Grafana. Only in site.local.tfvars."
  type        = string
  default     = ""
  sensitive   = true
}

variable "alert_channel" {
  description = "Channel the webhook posts to, when the service needs one."
  type        = string
  default     = "#training-alerts"
}

# ---- Images (pin them to tested versions) -----------------------------------------------------

variable "dcgm_exporter_image" {
  description = "NVIDIA's DCGM exporter; pick the tag matching your driver from its catalog page."
  type        = string
  default     = "nvcr.io/nvidia/k8s/dcgm-exporter:latest"
}

variable "node_exporter_image" {
  type    = string
  default = "quay.io/prometheus/node-exporter:latest"
}

variable "prometheus_image" {
  type    = string
  default = "quay.io/prometheus/prometheus:latest"
}

variable "alertmanager_image" {
  type    = string
  default = "quay.io/prometheus/alertmanager:latest"
}

variable "grafana_image" {
  type    = string
  default = "grafana/grafana-oss:latest"
}

variable "mlflow_image" {
  type    = string
  default = "ghcr.io/mlflow/mlflow:latest"
}
