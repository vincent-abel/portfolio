variable "kubeconfig_path" {
  description = "Kubeconfig of the cluster to deploy to."
  type        = string
  default     = "~/.kube/config"
}

variable "kube_context" {
  description = "Context in the kubeconfig; null uses its current context."
  type        = string
  default     = null
}

variable "namespace" {
  description = "Namespace of the app and its database."
  type        = string
  default     = "demo"
}

variable "public_name" {
  description = "DNS name clients use; it must be in the TLS certificate."
  type        = string
  default     = "app.example.com"
}

variable "gateway_image" {
  description = "Gateway image, with its tag."
  type        = string
  default     = "registry.example.com/demo/gateway:0.0.0"
}

variable "console_image" {
  description = "Console image, with its tag."
  type        = string
  default     = "registry.example.com/demo/console:0.0.0"
}

variable "gateway_replicas" {
  description = "Gateway pods, all on the same database."
  type        = number
  default     = 3
}

variable "admin_networks" {
  description = "CIDRs allowed to open the console through the gateway."
  type        = list(string)
  default     = ["198.51.100.0/24"]
}

variable "secrets_dir" {
  description = "Directory holding secrets.key (64 random bytes), csrf.key (32), tls.crt and tls.key. Keep it out of git."
  type        = string
  default     = "./secrets.local.d"
}

variable "pg_instances" {
  description = "PostgreSQL instances, one per node; 3 keeps a synchronous standby through one node failure."
  type        = number
  default     = 3
}

variable "pg_image" {
  description = "PostgreSQL image run by the operator."
  type        = string
  default     = "ghcr.io/cloudnative-pg/postgresql:17"
}

variable "pg_storage" {
  description = "Volume size of each PostgreSQL instance."
  type        = string
  default     = "20Gi"
}

variable "journal_storage" {
  description = "Volume size of each gateway pod's local journal."
  type        = string
  default     = "5Gi"
}

variable "install_cnpg" {
  description = "false when the CloudNativePG operator is already installed."
  type        = bool
  default     = true
}

variable "cnpg_namespace" {
  description = "Namespace of the CloudNativePG operator."
  type        = string
  default     = "cnpg-system"
}

variable "cnpg_chart_version" {
  description = "Version of the cloudnative-pg Helm chart (operator 1.25 or later)."
  type        = string
  default     = "0.0.0"
}

variable "migrate" {
  description = "true scales the gateway to 0 and runs the schema migration Job with gateway_image; set it back to false afterwards."
  type        = bool
  default     = false
}
