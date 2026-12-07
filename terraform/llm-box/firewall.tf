# The box's firewall: an nftables table of its own (inet llmbox), so Docker's rules are left alone.
# Input is dropped by default; open are SSH from admin_cidrs, 80 to all (ACME challenge and the
# redirect), 443 (TCP and UDP for HTTP/3) from web_cidrs, ICMP, and replies.
#
# A wrong ruleset could cut Terraform's own SSH access, so a change is applied in two steps:
#   1. firewall_apply loads the new ruleset and arms a timer that restores the previous one after
#      firewall_rollback_seconds.
#   2. firewall_confirm opens a NEW SSH connection, which only succeeds through the new rules,
#      then disarms the timer and enables the unit that loads the ruleset at boot.
# If step 2 cannot connect, the timer restores the previous ruleset and the apply fails.

locals {
  v4     = [for c in var.admin_cidrs : c if can(cidrnetmask(c))]
  v6     = [for c in var.admin_cidrs : c if !can(cidrnetmask(c))]
  web_v4 = [for c in var.web_cidrs : c if can(cidrnetmask(c))]
  web_v6 = [for c in var.web_cidrs : c if !can(cidrnetmask(c))]

  ruleset = templatefile("${path.module}/templates/firewall.nft.tftpl", {
    ssh_port = var.ssh_port
    admin_v4 = local.v4
    admin_v6 = local.v6
    web_v4   = local.web_v4
    web_v6   = local.web_v6
  })

  ssh_connection = {
    type        = "ssh"
    host        = var.ssh_host
    port        = var.ssh_port
    user        = var.ssh_user
    private_key = local.ssh_key
    agent       = local.ssh_key == null
  }
}

resource "terraform_data" "firewall_apply" {
  triggers_replace = sha256(local.ruleset)

  connection {
    type        = local.ssh_connection.type
    host        = local.ssh_connection.host
    port        = local.ssh_connection.port
    user        = local.ssh_connection.user
    private_key = local.ssh_connection.private_key
    agent       = local.ssh_connection.agent
  }

  provisioner "file" {
    content     = local.ruleset
    destination = "/tmp/llmbox-firewall.nft"
  }

  provisioner "file" {
    content     = file("${path.module}/templates/llmbox-firewall.service")
    destination = "/tmp/llmbox-firewall.service"
  }

  provisioner "remote-exec" {
    inline = [
      "set -eu",
      # Refuse a ruleset nft cannot parse before touching anything.
      "sudo nft -c -f /tmp/llmbox-firewall.nft",
      "sudo install -d -m 0755 /etc/llmbox",
      "if [ -f /etc/llmbox/firewall.nft ]; then sudo cp /etc/llmbox/firewall.nft /etc/llmbox/firewall.prev.nft; fi",
      "sudo install -m 0644 /tmp/llmbox-firewall.nft /etc/llmbox/firewall.nft",
      "sudo install -m 0644 /tmp/llmbox-firewall.service /etc/systemd/system/llmbox-firewall.service",
      "sudo systemctl daemon-reload",
      # The safety net: the previous ruleset, or none, comes back unless confirmed in time.
      "sudo systemctl stop llmbox-fw-rollback.timer 2>/dev/null || true",
      "sudo systemctl reset-failed llmbox-fw-rollback.service llmbox-fw-rollback.timer 2>/dev/null || true",
      "sudo systemd-run --unit llmbox-fw-rollback --on-active=${var.firewall_rollback_seconds} /bin/sh -c 'nft -f /etc/llmbox/firewall.prev.nft 2>/dev/null || nft delete table inet llmbox'",
      "sudo nft -f /etc/llmbox/firewall.nft",
    ]
  }
}

resource "terraform_data" "firewall_confirm" {
  triggers_replace = terraform_data.firewall_apply.id

  # A fresh connection: it proves SSH still works through the new ruleset.
  connection {
    type        = local.ssh_connection.type
    host        = local.ssh_connection.host
    port        = local.ssh_connection.port
    user        = local.ssh_connection.user
    private_key = local.ssh_connection.private_key
    agent       = local.ssh_connection.agent
    timeout     = "${floor(var.firewall_rollback_seconds / 2)}s"
  }

  provisioner "remote-exec" {
    inline = [
      "set -eu",
      "sudo systemctl stop llmbox-fw-rollback.timer",
      "sudo systemctl enable llmbox-firewall.service",
      "echo firewall confirmed",
    ]
  }
}
