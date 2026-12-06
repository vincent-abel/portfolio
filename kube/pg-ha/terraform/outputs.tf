output "gateway_address" {
  description = "External address of the gateway Service: point the gateway's public name at it."
  value = try(
    coalesce(
      data.kubernetes_service_v1.gateway.status[0].load_balancer[0].ingress[0].ip,
      data.kubernetes_service_v1.gateway.status[0].load_balancer[0].ingress[0].hostname,
    ),
    "pending: run terraform refresh once the load balancer has an address",
  )
}
