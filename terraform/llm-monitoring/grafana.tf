resource "random_password" "grafana_admin" {
  length  = 32
  special = false
}

resource "docker_image" "grafana" {
  name         = var.grafana_image
  keep_locally = true
}

resource "docker_volume" "grafana" {
  name = "grafana-data"
}

# Dashboards, with Prometheus as its data source and the GPU box dashboard provisioned from files.
resource "docker_container" "grafana" {
  name         = "grafana"
  image        = docker_image.grafana.image_id
  restart      = "unless-stopped"
  network_mode = "host"

  env = [
    "GF_SERVER_HTTP_ADDR=127.0.0.1",
    "GF_SERVER_HTTP_PORT=${local.ports.grafana}",
    "GF_SECURITY_ADMIN_USER=admin",
    "GF_SECURITY_ADMIN_PASSWORD=${random_password.grafana_admin.result}",
    "GF_USERS_ALLOW_SIGN_UP=false",
    "GF_ANALYTICS_REPORTING_ENABLED=false",
    "GF_ANALYTICS_CHECK_FOR_UPDATES=false",
  ]

  upload {
    file = "/etc/grafana/provisioning/datasources/prometheus.yml"
    content = templatefile("${path.module}/templates/grafana/datasource.yml.tftpl", {
      prometheus_url = "http://127.0.0.1:${local.ports.prometheus}"
    })
  }

  upload {
    file    = "/etc/grafana/provisioning/dashboards/files.yml"
    content = file("${path.module}/templates/grafana/dashboards.yml")
  }

  upload {
    file    = "/var/lib/grafana/dashboards/gpu-box.json"
    content = file("${path.module}/templates/grafana/gpu-box.json")
  }

  volumes {
    volume_name    = docker_volume.grafana.name
    container_path = "/var/lib/grafana"
  }

  security_opts = ["no-new-privileges:true"]
  log_driver    = "json-file"
  log_opts      = local.log_opts

  depends_on = [docker_container.prometheus]
}
