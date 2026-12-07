resource "docker_image" "alertmanager" {
  name         = var.alertmanager_image
  keep_locally = true
}

resource "docker_volume" "alertmanager" {
  name = "alertmanager-data"
}

# Groups, deduplicates and silences alerts, and posts them to the webhook when one is set.
resource "docker_container" "alertmanager" {
  name         = "alertmanager"
  image        = docker_image.alertmanager.image_id
  restart      = "unless-stopped"
  network_mode = "host"
  command = [
    "--config.file=/etc/alertmanager/alertmanager.yml",
    "--storage.path=/alertmanager",
    "--web.listen-address=127.0.0.1:${local.ports.alertmanager}",
    # A single instance: no cluster gossip port.
    "--cluster.listen-address=",
  ]

  upload {
    file = "/etc/alertmanager/alertmanager.yml"
    content = templatefile("${path.module}/templates/alertmanager.yml.tftpl", {
      webhook_url = var.alert_webhook_url
      channel     = var.alert_channel
    })
  }

  volumes {
    volume_name    = docker_volume.alertmanager.name
    container_path = "/alertmanager"
  }

  security_opts = ["no-new-privileges:true"]
  log_driver    = "json-file"
  log_opts      = local.log_opts
}
