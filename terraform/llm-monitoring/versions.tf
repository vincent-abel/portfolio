# Monitoring for training and serving on one GPU box: GPU and host metrics (DCGM exporter, node
# exporter), Prometheus with alert rules, Alertmanager, Grafana, and an MLflow tracking server.
# Every UI listens on the box's loopback only: reach them through an SSH tunnel (README.md).
terraform {
  required_version = ">= 1.6"

  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.6"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # The state holds Grafana's admin password and the alert webhook URL: keep it in an encrypted
  # backend, declared in a git-ignored backend.local.tf.
}

# The box's Docker daemon, through SSH: the SSH user must be in the docker group.
provider "docker" {
  host     = "ssh://${var.ssh_user}@${var.ssh_host}:${var.ssh_port}"
  ssh_opts = ["-o", "StrictHostKeyChecking=yes", "-o", "ServerAliveInterval=30"]
}
