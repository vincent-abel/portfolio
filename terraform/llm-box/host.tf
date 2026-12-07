# Stops early, with a clear message, when the box is not ready for GPU containers.
resource "terraform_data" "host_check" {
  connection {
    type        = local.ssh_connection.type
    host        = local.ssh_connection.host
    port        = local.ssh_connection.port
    user        = local.ssh_connection.user
    private_key = local.ssh_connection.private_key
    agent       = local.ssh_connection.agent
  }

  provisioner "remote-exec" {
    inline = [
      "set -eu",
      "command -v nvidia-smi >/dev/null || { echo 'no NVIDIA driver (nvidia-smi missing)'; exit 1; }",
      "nvidia-smi -L",
      "docker info --format '{{json .Runtimes}}' | grep -q nvidia || { echo 'Docker has no nvidia runtime: install the NVIDIA Container Toolkit'; exit 1; }",
      "command -v nft >/dev/null || { echo 'nftables missing'; exit 1; }",
      "sudo -n true || { echo 'the SSH user needs passwordless sudo'; exit 1; }",
      "sudo install -d -m 0755 ${var.models_dir}",
    ]
  }
}
