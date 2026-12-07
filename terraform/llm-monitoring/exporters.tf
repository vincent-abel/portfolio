# GPU metrics from NVIDIA DCGM: utilisation, memory, power, temperature, clocks, ECC and Xid
# errors, NVLink and PCIe traffic, and with profiling on, tensor-core and SM activity.
resource "docker_image" "dcgm_exporter" {
  name         = var.dcgm_exporter_image
  keep_locally = true
}

resource "docker_container" "dcgm_exporter" {
  name    = "dcgm-exporter"
  image   = docker_image.dcgm_exporter.image_id
  restart = "unless-stopped"
  gpus    = "all"

  ports {
    internal = local.ports.dcgm_exporter
    external = local.ports.dcgm_exporter
    ip       = "127.0.0.1"
  }

  dynamic "capabilities" {
    for_each = var.dcgm_profiling_metrics ? [1] : []
    content {
      add = ["SYS_ADMIN"]
    }
  }

  log_driver = "json-file"
  log_opts   = local.log_opts
}

# Host metrics: CPU, memory, disks, network, and the filesystems seen from the host.
resource "docker_image" "node_exporter" {
  name         = var.node_exporter_image
  keep_locally = true
}

resource "docker_container" "node_exporter" {
  name         = "node-exporter"
  image        = docker_image.node_exporter.image_id
  restart      = "unless-stopped"
  network_mode = "host"
  pid_mode     = "host"
  command = [
    "--path.rootfs=/host",
    "--web.listen-address=127.0.0.1:${local.ports.node_exporter}",
    "--collector.filesystem.mount-points-exclude=^/(dev|proc|sys|run|var/lib/docker/.+)($|/)",
  ]

  volumes {
    host_path      = "/"
    container_path = "/host"
    read_only      = true
  }

  security_opts = ["no-new-privileges:true"]
  log_driver    = "json-file"
  log_opts      = local.log_opts
}
