# Containers talk over this network by name; nothing on it is published outside the box.
resource "docker_network" "llm" {
  name = "llm"
}

# The key the UI uses to call the engine; the engine refuses calls without it.
resource "random_password" "engine_api_key" {
  length  = 48
  special = false
}

resource "docker_image" "engine" {
  name         = local.engine.image
  keep_locally = true
}

resource "docker_container" "engine" {
  name    = "engine"
  image   = docker_image.engine.image_id
  restart = "unless-stopped"
  command = local.engine.command
  env     = local.engine.env

  # Every GPU of the box (the NVIDIA Container Toolkit must be installed, host.tf checks it).
  gpus = "all"
  # vLLM shares tensors between its workers through /dev/shm.
  shm_size = 16384

  networks_advanced {
    name    = docker_network.llm.id
    aliases = ["engine"]
  }

  # Models are downloaded once, on the first start; a big model takes a while.
  mounts {
    type   = "bind"
    source = var.models_dir
    target = "/models"
  }

  security_opts = ["no-new-privileges:true"]

  log_driver = "json-file"
  log_opts   = { "max-size" = "50m", "max-file" = "3" }

  depends_on = [terraform_data.host_check]
}
