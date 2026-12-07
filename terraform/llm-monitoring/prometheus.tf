resource "docker_image" "prometheus" {
  name         = var.prometheus_image
  keep_locally = true
}

resource "docker_volume" "prometheus" {
  name = "prometheus-data"
}

# Scrapes the exporters, keeps metrics for var.retention, evaluates the alert rules and sends
# firing alerts to Alertmanager.
resource "docker_container" "prometheus" {
  name         = "prometheus"
  image        = docker_image.prometheus.image_id
  restart      = "unless-stopped"
  network_mode = "host"
  command = [
    "--config.file=/etc/prometheus/prometheus.yml",
    "--storage.tsdb.path=/prometheus",
    "--storage.tsdb.retention.time=${var.retention}",
    "--web.listen-address=127.0.0.1:${local.ports.prometheus}",
  ]

  upload {
    file = "/etc/prometheus/prometheus.yml"
    content = templatefile("${path.module}/templates/prometheus.yml.tftpl", {
      box_name        = var.box_name
      scrape_interval = var.scrape_interval
      ports           = local.ports
    })
  }

  upload {
    file = "/etc/prometheus/rules/gpu-box.yml"
    content = templatefile("${path.module}/templates/alerts.yml.tftpl", {
      stall_alert = var.training_stall_alert
      gpu_temp    = var.gpu_temp_alert_celsius
      mountpoints = join("|", var.disk_alert_mountpoints)
    })
  }

  volumes {
    volume_name    = docker_volume.prometheus.name
    container_path = "/prometheus"
  }

  security_opts = ["no-new-privileges:true"]
  log_driver    = "json-file"
  log_opts      = local.log_opts

  depends_on = [docker_container.alertmanager]
}
