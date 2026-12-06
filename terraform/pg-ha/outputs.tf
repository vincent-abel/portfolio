output "gateway_address" {
  description = "External address of the gateway Service: point public_name at it."
  value = try(
    coalesce(
      kubernetes_service_v1.gateway.status[0].load_balancer[0].ingress[0].ip,
      kubernetes_service_v1.gateway.status[0].load_balancer[0].ingress[0].hostname,
    ),
    "pending",
  )
}

output "database_primary" {
  description = "In-cluster address that always reaches the PostgreSQL primary."
  value       = "${local.pg_name}-rw.${var.namespace}.svc"
}
