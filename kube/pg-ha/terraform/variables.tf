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

variable "overlay_path" {
  description = "The filled-in Kustomize overlay (../README.md, Install), relative to this directory."
  type        = string
  default     = "../overlay.local.d"
}

variable "cnpg_namespace" {
  description = "Namespace of the CloudNativePG operator. Another name than cnpg-system also needs base/network-policy.yaml changed."
  type        = string
  default     = "cnpg-system"
}

variable "cnpg_chart_version" {
  description = "Version of the cloudnative-pg Helm chart; it must install operator 1.25 or later."
  type        = string
  default     = "0.0.0"
}

variable "install_cnpg" {
  description = "false when the operator is already installed in the cluster."
  type        = bool
  default     = true
}
