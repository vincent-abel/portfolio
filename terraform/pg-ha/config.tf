# Settings, rendered from templates with this declaration's variables.
resource "kubernetes_config_map_v1" "gateway" {
  metadata {
    name      = "gateway-config"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }
  data = {
    "gateway.json" = templatefile("${path.module}/config/gateway.json.tftpl", {
      replicas_ha    = var.gateway_replicas > 1
      pg_host        = "${local.pg_name}-rw"
      admin_networks = join(", ", var.admin_networks)
    })
  }
}

resource "kubernetes_config_map_v1" "console" {
  metadata {
    name      = "console-config"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }
  data = {
    "console.json" = templatefile("${path.module}/config/console.json.tftpl", {
      public_name = var.public_name
    })
  }
}

# The same keys on every pod: a gateway whose key differs from the others' refuses to start.
resource "kubernetes_secret_v1" "gateway" {
  metadata {
    name      = "gateway-secrets"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }
  binary_data = {
    "secrets.key" = filebase64("${var.secrets_dir}/secrets.key")
    "tls.crt"     = filebase64("${var.secrets_dir}/tls.crt")
    "tls.key"     = filebase64("${var.secrets_dir}/tls.key")
  }
}

# Shared by the console replicas, so a form rendered by one pod is accepted by another.
resource "kubernetes_secret_v1" "console" {
  metadata {
    name      = "console-secrets"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }
  binary_data = {
    "csrf.key" = filebase64("${var.secrets_dir}/csrf.key")
  }
}
