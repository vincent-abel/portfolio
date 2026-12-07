locals {
  # The engine's OpenAI-compatible API, on the private Docker network only.
  engine_port = 8000
  engine_url  = "http://engine:${local.engine_port}/v1"
  # The UI, published on the box's loopback only, for the proxy.
  webui_port = 8080

  engines = {
    vllm = {
      image = var.vllm_image
      command = concat([
        "--model", var.model,
        "--served-model-name", var.served_model_name,
        "--host", "0.0.0.0",
        "--port", tostring(local.engine_port),
        "--max-model-len", tostring(var.max_context),
        "--gpu-memory-utilization", tostring(var.gpu_memory_fraction),
      ], var.engine_extra_args)
      env = [
        "VLLM_API_KEY=${random_password.engine_api_key.result}",
        "HF_HOME=/models",
        "HF_TOKEN=${var.hf_token}",
      ]
    }
    llamacpp = {
      image = var.llamacpp_image
      command = concat([
        "-hf", var.model,
        "--alias", var.served_model_name,
        "--host", "0.0.0.0",
        "--port", tostring(local.engine_port),
        "--ctx-size", tostring(var.max_context),
        "--n-gpu-layers", "999",
      ], var.engine_extra_args)
      env = [
        "LLAMA_API_KEY=${random_password.engine_api_key.result}",
        "LLAMA_CACHE=/models",
        "HF_TOKEN=${var.hf_token}",
      ]
    }
  }
  engine = local.engines[var.engine]

  # The SSH connection of the provisioners (firewall.tf, host.tf).
  ssh_key = var.ssh_private_key_path == null ? null : file(var.ssh_private_key_path)
}
