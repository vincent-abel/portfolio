resource "docker_image" "caddy" {
  name         = var.caddy_image
  keep_locally = true
}

# Certificates and the ACME account: kept across restarts, so Let's Encrypt's rate limits are
# never hit by a redeploy.
resource "docker_volume" "caddy_data" {
  name = "caddy-data"
}

resource "docker_volume" "caddy_config" {
  name = "caddy-config"
}

# The only service listening on the network: HTTPS on 443 (and HTTP/3), port 80 for the ACME
# challenge and the redirect to HTTPS. Host networking keeps its ports under the host firewall's
# input chain, instead of Docker's own forwarding rules, and gives it the client's real address.
resource "docker_container" "caddy" {
  name         = "caddy"
  image        = docker_image.caddy.image_id
  restart      = "unless-stopped"
  network_mode = "host"

  upload {
    file = "/etc/caddy/Caddyfile"
    content = templatefile("${path.module}/templates/Caddyfile.tftpl", {
      domain_name  = var.domain_name
      acme_email   = var.acme_email
      acme_staging = var.acme_staging
      upstream     = "127.0.0.1:${local.webui_port}"
    })
  }

  volumes {
    volume_name    = docker_volume.caddy_data.name
    container_path = "/data"
  }
  volumes {
    volume_name    = docker_volume.caddy_config.name
    container_path = "/config"
  }

  capabilities {
    drop = ["ALL"]
    add  = ["NET_BIND_SERVICE"]
  }
  security_opts = ["no-new-privileges:true"]

  log_driver = "json-file"
  log_opts   = { "max-size" = "20m", "max-file" = "3" }

  # Port 80 must be open before the certificate is requested.
  depends_on = [terraform_data.firewall_confirm, docker_container.webui]
}
