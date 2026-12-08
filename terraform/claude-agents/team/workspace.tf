# The team's workspace: its agents, environments, vaults and API keys stay apart from other teams',
# with their own spend limit and members.
resource "anthropic_workspace" "team" {
  name = var.team

  tags = {
    team       = var.team
    managed-by = "terraform"
  }
}

# Hard monthly ceiling: past it, requests from the workspace are refused until the next month.
# Each scheduled session also carries its own budget (../agent/deployment.tf).
resource "anthropic_beta_spend_limit" "team" {
  amount = tostring(var.monthly_spend_limit_usd * 100) # cents
  period = "monthly"
  scope = {
    workspace = { workspace_id = anthropic_workspace.team.id }
  }
}
