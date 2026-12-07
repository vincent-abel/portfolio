output "tunnel" {
  description = "Opens every UI on your workstation's localhost."
  value = join(" ", concat(
    ["ssh -N"],
    [for p in ["grafana", "prometheus", "alertmanager", "mlflow"] : "-L ${local.ports[p]}:127.0.0.1:${local.ports[p]}"],
    ["-p ${var.ssh_port} ${var.ssh_user}@${var.ssh_host}"],
  ))
}

output "urls" {
  description = "Through the tunnel."
  value = {
    grafana      = "http://localhost:${local.ports.grafana}"
    prometheus   = "http://localhost:${local.ports.prometheus}"
    alertmanager = "http://localhost:${local.ports.alertmanager}"
    mlflow       = "http://localhost:${local.ports.mlflow}"
  }
}

output "mlflow_tracking_uri" {
  description = "For training scripts running on the box."
  value       = "http://127.0.0.1:${local.ports.mlflow}"
}

output "grafana_admin_password" {
  description = "terraform output -raw grafana_admin_password"
  value       = random_password.grafana_admin.result
  sensitive   = true
}
