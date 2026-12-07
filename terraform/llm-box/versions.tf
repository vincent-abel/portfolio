# A self-hosted LLM on one GPU box: an inference engine (vLLM or llama.cpp), a chat web UI, and
# a TLS reverse proxy with a Let's Encrypt certificate, behind an nftables firewall. Terraform
# drives the box over SSH; the box itself is prepared beforehand (README.md, Requirements).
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
    # Only used when manage_dns is true (dns.tf).
    dns = {
      source  = "hashicorp/dns"
      version = "~> 3.4"
    }
  }

  # The state holds the generated API key and the UI's session secret, and the Hugging Face and
  # DNS keys you pass. Keep it in an encrypted backend, declared in a git-ignored backend.local.tf.
}

# The box's Docker daemon, reached through SSH: the SSH user must be in the docker group.
provider "docker" {
  host     = "ssh://${var.ssh_user}@${var.ssh_host}:${var.ssh_port}"
  ssh_opts = ["-o", "StrictHostKeyChecking=yes", "-o", "ServerAliveInterval=30"]
}

# RFC 2136 dynamic DNS updates, signed with a TSIG key (BIND, Knot, PowerDNS and others).
provider "dns" {
  update {
    server        = var.dns_server
    key_name      = var.dns_tsig_key_name
    key_algorithm = var.dns_tsig_algorithm
    key_secret    = var.dns_tsig_secret
  }
}
