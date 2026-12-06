# Schema migration, as planned maintenance: with migrate = true, the StatefulSet goes to 0 pods
# (and Terraform waits for that), then this Job runs `gateway migrate --yes` with gateway_image
# and Terraform waits for it to finish. Then set migrate = false and apply: the pods come back.
resource "kubernetes_job_v1" "migrate" {
  count = var.migrate ? 1 : 0

  metadata {
    name      = "gateway-migrate"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }

  wait_for_completion = true
  timeouts {
    create = "30m"
  }

  spec {
    backoff_limit = 0

    template {
      metadata {
        labels = merge(local.labels, local.pg_client, { "app.kubernetes.io/name" = "gateway-migrate" })
      }
      spec {
        restart_policy                  = "Never"
        enable_service_links            = false
        automount_service_account_token = false

        security_context {
          run_as_non_root = true
          run_as_user     = local.uid
          run_as_group    = local.uid
          fs_group        = local.uid
          seccomp_profile {
            type = "RuntimeDefault"
          }
        }

        init_container {
          name    = "keys"
          image   = var.gateway_image
          command = ["/bin/sh", "-ec", local.copy_keys]
          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }
          volume_mount {
            name       = "gateway-secrets"
            mount_path = "/in/gateway"
            read_only  = true
          }
          volume_mount {
            name       = "postgres-password"
            mount_path = "/in/postgres"
            read_only  = true
          }
          volume_mount {
            name       = "postgres-ca"
            mount_path = "/in/postgres-ca"
            read_only  = true
          }
          volume_mount {
            name       = "gateway-keys"
            mount_path = "/run/app/gateway"
          }
        }

        container {
          name  = "migrate"
          image = var.gateway_image
          args  = ["--config", "/etc/gateway/gateway.json", "migrate", "--yes"]
          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }
          volume_mount {
            name       = "gateway-config"
            mount_path = "/etc/gateway"
            read_only  = true
          }
          volume_mount {
            name       = "gateway-keys"
            mount_path = "/run/app/gateway"
            read_only  = true
          }
          # Its backup goes on the first pod's journal volume, free while the pods are stopped.
          volume_mount {
            name       = "journal"
            mount_path = "/var/lib/gateway"
          }
          volume_mount {
            name       = "tmp"
            mount_path = "/tmp"
          }
        }

        volume {
          name = "gateway-config"
          config_map {
            name = kubernetes_config_map_v1.gateway.metadata[0].name
          }
        }
        volume {
          name = "gateway-secrets"
          secret {
            secret_name  = kubernetes_secret_v1.gateway.metadata[0].name
            default_mode = "0400"
          }
        }
        volume {
          name = "postgres-password"
          secret {
            secret_name  = "${local.pg_name}-app"
            default_mode = "0400"
            items {
              key  = "password"
              path = "password"
            }
          }
        }
        volume {
          name = "postgres-ca"
          secret {
            secret_name  = "${local.pg_name}-ca"
            default_mode = "0444"
            items {
              key  = "ca.crt"
              path = "ca.crt"
            }
          }
        }
        volume {
          name = "gateway-keys"
          empty_dir {
            medium     = "Memory"
            size_limit = "1Mi"
          }
        }
        volume {
          name = "journal"
          persistent_volume_claim {
            claim_name = "journal-gateway-0"
          }
        }
        volume {
          name = "tmp"
          empty_dir {
            medium     = "Memory"
            size_limit = "16Mi"
          }
        }
      }
    }
  }

  depends_on = [kubernetes_stateful_set_v1.gateway]
}
