# Renders the llm-monitoring configuration templates with sample values, so the CI can check
# them with promtool and amtool. Keep the arguments in step with prometheus.tf and alertmanager.tf.
terraform {
  required_version = ">= 1.6"
}

locals {
  templates = "${path.module}/../../terraform/llm-monitoring/templates"
}

output "prometheus" {
  value = templatefile("${local.templates}/prometheus.yml.tftpl", {
    box_name        = "gpu-box-ci"
    scrape_interval = "15s"
    ports = {
      node_exporter = 9100
      dcgm_exporter = 9400
      prometheus    = 9090
      alertmanager  = 9093
      grafana       = 3000
      mlflow        = 5000
    }
  })
}

output "alerts" {
  value = templatefile("${local.templates}/alerts.yml.tftpl", {
    stall_alert = true
    gpu_temp    = 85
    mountpoints = join("|", ["/", "/srv"])
  })
}

# Both branches of the template: without a webhook, and with one.
output "alertmanager_no_webhook" {
  value = templatefile("${local.templates}/alertmanager.yml.tftpl", {
    webhook_url = ""
    channel     = "#training-alerts"
  })
}

output "alertmanager_webhook" {
  value = templatefile("${local.templates}/alertmanager.yml.tftpl", {
    webhook_url = "https://chat.example.com/hooks/ci"
    channel     = "#training-alerts"
  })
}
