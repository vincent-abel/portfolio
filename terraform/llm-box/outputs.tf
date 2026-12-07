output "url" {
  description = "The chat UI. The first account created on it is the admin."
  value       = "https://${var.domain_name}"
}

output "dns_record" {
  description = "The record domain_name needs (created by Terraform when manage_dns is true)."
  value       = "${var.domain_name}. ${var.dns_ttl} IN A ${var.public_ip}"
}

output "engine_api_key" {
  description = "Key of the engine's OpenAI-compatible API (reachable only on the box's Docker network): terraform output -raw engine_api_key."
  value       = random_password.engine_api_key.result
  sensitive   = true
}
