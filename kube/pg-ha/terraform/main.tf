# 1. The operator that runs the PostgreSQL cluster.
resource "helm_release" "cnpg" {
  count = var.install_cnpg ? 1 : 0

  name             = "cnpg"
  repository       = "https://cloudnative-pg.github.io/charts"
  chart            = "cloudnative-pg"
  version          = var.cnpg_chart_version
  namespace        = var.cnpg_namespace
  create_namespace = true
  # Its CRDs and webhook must be up before the Cluster object is applied.
  wait = true
}

# 2. The overlay, rendered like `kubectl kustomize`, applied in the provider's three priority
# groups: namespaces and CRDs first, then most objects, then webhook configurations last.
data "kustomization_build" "suite" {
  path = var.overlay_path
}

locals {
  build = data.kustomization_build.suite
  # Secrets stay out of the plan output.
  manifest = {
    for id, m in local.build.manifests :
    id => startswith(id, "_/Secret/") ? sensitive(m) : m
  }
}

resource "kustomization_resource" "p0" {
  for_each   = local.build.ids_prio[0]
  manifest   = local.manifest[each.value]
  depends_on = [helm_release.cnpg]
}

resource "kustomization_resource" "p1" {
  for_each = local.build.ids_prio[1]
  manifest = local.manifest[each.value]
  # Waits for each object to be ready: the PostgreSQL cluster, then the gateway's pods.
  wait = true
  timeouts {
    create = "15m"
    update = "15m"
  }
  depends_on = [kustomization_resource.p0]
}

resource "kustomization_resource" "p2" {
  for_each   = local.build.ids_prio[2]
  manifest   = local.manifest[each.value]
  depends_on = [kustomization_resource.p1]
}

# 3. The address to point the gateway's public name at.
data "kubernetes_service_v1" "gateway" {
  metadata {
    name      = "gateway"
    namespace = "demo"
  }
  depends_on = [kustomization_resource.p1]
}
