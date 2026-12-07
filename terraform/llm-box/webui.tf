resource "random_password" "webui_secret" {
  length  = 64
  special = false
}

resource "docker_image" "webui" {
  name         = var.webui_image
  keep_locally = true
}

# Accounts, chats and settings.
resource "docker_volume" "webui" {
  name = "webui-data"
}

# The chat UI, on the engine's OpenAI-compatible API. Published on 127.0.0.1 only: the proxy is
# its only way in.
resource "docker_container" "webui" {
  name    = "webui"
  image   = docker_image.webui.image_id
  restart = "unless-stopped"

  env = [
    "OPENAI_API_BASE_URL=${local.engine_url}",
    "OPENAI_API_KEY=${random_password.engine_api_key.result}",
    "ENABLE_OPENAI_API=True",
    "ENABLE_OLLAMA_API=False",
    "WEBUI_URL=https://${var.domain_name}",
    "WEBUI_SECRET_KEY=${random_password.webui_secret.result}",
    "ENABLE_SIGNUP=${var.webui_signup ? "True" : "False"}",
    "DEFAULT_USER_ROLE=pending",
  ]

  networks_advanced {
    name = docker_network.llm.id
  }

  ports {
    internal = local.webui_port
    external = local.webui_port
    ip       = "127.0.0.1"
  }

  volumes {
    volume_name    = docker_volume.webui.name
    container_path = "/app/backend/data"
  }

  security_opts = ["no-new-privileges:true"]

  log_driver = "json-file"
  log_opts   = { "max-size" = "20m", "max-file" = "3" }

  depends_on = [docker_container.engine]
}
