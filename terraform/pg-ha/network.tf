# Only the gateway port is open on its pods.
resource "kubernetes_network_policy_v1" "gateway" {
  metadata {
    name      = "gateway"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
  }
  spec {
    pod_selector {
      match_labels = local.gateway_sel
    }
    policy_types = ["Ingress"]
    ingress {
      ports {
        protocol = "TCP"
        port     = "9443"
      }
    }
  }
}

# Only the gateway, its migration Job, the other instances and the operator reach PostgreSQL.
resource "kubernetes_network_policy_v1" "pg" {
  metadata {
    name      = local.pg_name
    namespace = kubernetes_namespace_v1.app.metadata[0].name
  }
  spec {
    pod_selector {
      match_labels = { "cnpg.io/cluster" = local.pg_name }
    }
    policy_types = ["Ingress"]

    ingress {
      from {
        pod_selector {
          match_labels = local.pg_client
        }
      }
      ports {
        protocol = "TCP"
        port     = "5432"
      }
    }

    ingress {
      from {
        pod_selector {
          match_labels = { "cnpg.io/cluster" = local.pg_name }
        }
      }
      from {
        namespace_selector {
          match_labels = { "kubernetes.io/metadata.name" = var.cnpg_namespace }
        }
      }
      ports {
        protocol = "TCP"
        port     = "5432"
      }
      ports {
        protocol = "TCP"
        port     = "8000"
      }
    }
  }
}
