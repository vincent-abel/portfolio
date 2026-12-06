# The gateway: a StatefulSet of pods on one database. Each pod has its own journal volume and runs
# the console beside the gateway, on loopback only.
resource "kubernetes_stateful_set_v1" "gateway" {
  metadata {
    name      = "gateway"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }

  # Waits until every pod is ready (or gone, while migrating).
  wait_for_rollout = true

  spec {
    service_name          = kubernetes_service_v1.gateway_pods.metadata[0].name
    replicas              = var.migrate ? 0 : var.gateway_replicas
    pod_management_policy = "Parallel"

    selector {
      match_labels = local.gateway_sel
    }

    update_strategy {
      type = "RollingUpdate"
    }

    template {
      metadata {
        labels = merge(local.labels, local.gateway_sel, local.pg_client)
        annotations = {
          # A changed setting or key rolls the pods.
          "checksum/config" = sha256(join("", [
            kubernetes_config_map_v1.gateway.data["gateway.json"],
            kubernetes_config_map_v1.console.data["console.json"],
            kubernetes_secret_v1.gateway.metadata[0].resource_version,
            kubernetes_secret_v1.console.metadata[0].resource_version,
          ]))
        }
      }

      spec {
        # The public name resolves to this pod, so the console's admin calls stay on loopback and
        # the gateway trusts only 127.0.0.1 as a forwarding proxy.
        host_aliases {
          ip        = "127.0.0.1"
          hostnames = [var.public_name]
        }
        enable_service_links             = false
        automount_service_account_token  = false
        termination_grace_period_seconds = 30

        security_context {
          run_as_non_root = true
          run_as_user     = local.uid
          run_as_group    = local.uid
          fs_group        = local.uid
          seccomp_profile {
            type = "RuntimeDefault"
          }
        }

        topology_spread_constraint {
          max_skew           = 1
          topology_key       = "kubernetes.io/hostname"
          when_unsatisfiable = "ScheduleAnyway"
          label_selector {
            match_labels = local.gateway_sel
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
            name       = "console-secrets"
            mount_path = "/in/console"
            read_only  = true
          }
          volume_mount {
            name       = "gateway-keys"
            mount_path = "/run/app/gateway"
          }
          volume_mount {
            name       = "console-keys"
            mount_path = "/run/app/console"
          }
        }

        container {
          name  = "gateway"
          image = var.gateway_image
          args  = ["--config", "/etc/gateway/gateway.json"]

          port {
            name           = "https"
            container_port = 9443
          }

          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }

          # Traffic only to pods that reach the database with a current schema.
          readiness_probe {
            http_get {
              path   = "/readyz"
              port   = "https"
              scheme = "HTTPS"
            }
            period_seconds    = 5
            failure_threshold = 2
          }
          liveness_probe {
            http_get {
              path   = "/healthz"
              port   = "https"
              scheme = "HTTPS"
            }
            period_seconds    = 10
            failure_threshold = 3
          }
          startup_probe {
            http_get {
              path   = "/healthz"
              port   = "https"
              scheme = "HTTPS"
            }
            period_seconds    = 2
            failure_threshold = 60
          }

          # Leaves the Service time to drop this pod before SIGTERM.
          lifecycle {
            pre_stop {
              exec {
                command = ["/bin/sleep", "5"]
              }
            }
          }

          resources {
            requests = { cpu = "250m", memory = "512Mi" }
            limits   = { memory = "2Gi" }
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
          volume_mount {
            name       = "journal"
            mount_path = "/var/lib/gateway"
          }
          volume_mount {
            name       = "tmp"
            mount_path = "/tmp"
          }
        }

        # Listens on loopback only, out of the kubelet's reach: no probe, restarted if it exits.
        container {
          name  = "console"
          image = var.console_image
          args  = ["--config", "/etc/console/console.json"]

          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }

          resources {
            requests = { cpu = "50m", memory = "64Mi" }
            limits   = { memory = "1Gi" }
          }

          volume_mount {
            name       = "console-config"
            mount_path = "/etc/console"
            read_only  = true
          }
          volume_mount {
            name       = "console-keys"
            mount_path = "/run/app/console"
            read_only  = true
          }
        }

        volume {
          name = "gateway-config"
          config_map {
            name = kubernetes_config_map_v1.gateway.metadata[0].name
          }
        }
        volume {
          name = "console-config"
          config_map {
            name = kubernetes_config_map_v1.console.metadata[0].name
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
          name = "console-secrets"
          secret {
            secret_name  = kubernetes_secret_v1.console.metadata[0].name
            default_mode = "0400"
          }
        }
        # Made by the operator.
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
          name = "console-keys"
          empty_dir {
            medium     = "Memory"
            size_limit = "1Mi"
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

    # Each pod's local journal: after a crash the pod restarts on the same volume and replays it.
    volume_claim_template {
      metadata {
        name = "journal"
      }
      spec {
        access_modes = ["ReadWriteOnce"]
        resources {
          requests = { storage = var.journal_storage }
        }
      }
    }
  }

  depends_on = [kubernetes_manifest.pg]
}

# The address clients and browsers use. TCP passes through: the gateway terminates TLS itself, so
# clients can pin its certificate. Local traffic policy keeps the client's address.
resource "kubernetes_service_v1" "gateway" {
  metadata {
    name      = "gateway"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }
  spec {
    type                    = "LoadBalancer"
    external_traffic_policy = "Local"
    selector                = local.gateway_sel
    port {
      name        = "https"
      port        = 9443
      target_port = "https"
    }
  }
}

# The StatefulSet's pod names.
resource "kubernetes_service_v1" "gateway_pods" {
  metadata {
    name      = "gateway-pods"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }
  spec {
    cluster_ip = "None"
    selector   = local.gateway_sel
    port {
      name        = "https"
      port        = 9443
      target_port = "https"
    }
  }
}

# A node drain stops one pod at a time.
resource "kubernetes_pod_disruption_budget_v1" "gateway" {
  metadata {
    name      = "gateway"
    namespace = kubernetes_namespace_v1.app.metadata[0].name
    labels    = local.labels
  }
  spec {
    max_unavailable = "1"
    selector {
      match_labels = local.gateway_sel
    }
  }
}
