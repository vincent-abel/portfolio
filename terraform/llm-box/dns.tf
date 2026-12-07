# The A record of domain_name, when manage_dns is true. Let's Encrypt can only issue the
# certificate once this name resolves to public_ip and port 80 reaches the box.
resource "dns_a_record_set" "llm" {
  count = var.manage_dns ? 1 : 0

  zone      = var.dns_zone
  name      = trimsuffix(trimsuffix(var.domain_name, "."), ".${trimsuffix(var.dns_zone, ".")}")
  addresses = [var.public_ip]
  ttl       = var.dns_ttl
}
