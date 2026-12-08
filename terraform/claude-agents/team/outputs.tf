# What ../agent and the CI workflow need.

output "workspace_id" {
  value = anthropic_workspace.team.id
}

output "service_account_id" {
  value = anthropic_service_account.ci.id
}

output "federation_rule_id" {
  value = anthropic_federation_rule.deploy.id
}
