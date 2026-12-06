# The operator that runs PostgreSQL: replication, failover, certificates, the role's password.
resource "helm_release" "cnpg" {
  count = var.install_cnpg ? 1 : 0

  name             = "cnpg"
  repository       = "https://cloudnative-pg.github.io/charts"
  chart            = "cloudnative-pg"
  version          = var.cnpg_chart_version
  namespace        = var.cnpg_namespace
  create_namespace = true
  wait             = true
}

# Three instances, one per node. Every commit waits for one standby (dataDurability: required), so
# a failover loses no committed write. The pg-rw Service always points at the primary. The operator
# creates pg-app (the app role's password) and pg-ca (the CA of the server certificate).
# kubernetes_manifest needs the Cluster CRD at plan time: on a new cluster, apply
# -target=helm_release.cnpg first (README.md).
resource "kubernetes_manifest" "pg" {
  manifest = {
    apiVersion = "postgresql.cnpg.io/v1"
    kind       = "Cluster"
    metadata = {
      name      = local.pg_name
      namespace = kubernetes_namespace_v1.app.metadata[0].name
      labels    = local.labels
    }
    spec = {
      instances             = var.pg_instances
      imageName             = var.pg_image
      primaryUpdateStrategy = "unsupervised"
      postgresql = {
        synchronous = {
          method         = "any"
          number         = 1
          dataDurability = "required"
        }
        parameters = { max_connections = "100" }
      }
      bootstrap = {
        initdb = { database = "app", owner = "app" }
      }
      storage = { size = var.pg_storage }
      affinity = {
        enablePodAntiAffinity = true
        topologyKey           = "kubernetes.io/hostname"
        podAntiAffinityType   = "required"
      }
      resources = {
        requests = { cpu = "500m", memory = "1Gi" }
        limits   = { memory = "2Gi" }
      }
    }
  }

  wait {
    condition {
      type   = "Ready"
      status = "True"
    }
  }
  timeouts {
    create = "15m"
    update = "15m"
  }

  depends_on = [helm_release.cnpg]
}
