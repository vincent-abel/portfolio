resource "kubernetes_namespace_v1" "app" {
  metadata {
    name = var.namespace
    labels = merge(local.labels, {
      # Every pod here must run non-root, read-only, with no capability.
      "pod-security.kubernetes.io/enforce" = "restricted"
    })
  }
}
