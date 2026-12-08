# The identity CI deploys the agents with: a service account that can build in the team's workspace
# and nothing else. CI holds no key: each run trades its GitHub OIDC token for a one-hour access
# token through the federation rule below.

resource "anthropic_service_account" "ci" {
  name        = "${var.team}-agents-ci"
  description = "Deploys the ${var.team} team's agents from CI."
  # organization_role stays "developer": it can't manage the organization.

  # A rename replaces the account, and the API won't archive the old one while the federation
  # rule still targets it.
  lifecycle {
    create_before_destroy = true
  }
}

resource "anthropic_workspace_service_account" "ci" {
  workspace_id       = anthropic_workspace.team.id
  service_account_id = anthropic_service_account.ci.id
  workspace_role     = "workspace_developer"
}

# GitHub's OIDC issuer, once per organization. Its signing keys come from OIDC discovery.
resource "anthropic_federation_issuer" "github" {
  count = var.github_issuer_exists ? 0 : 1

  name       = "github-actions"
  issuer_url = "https://token.actions.githubusercontent.com"
}

data "anthropic_federation_issuers" "all" {
  count = var.github_issuer_exists ? 1 : 0
}

locals {
  github_issuer_id = var.github_issuer_exists ? one([
    for i in data.anthropic_federation_issuers.all[0].items : i.id
    if i.issuer_url == "https://token.actions.githubusercontent.com"
  ]) : anthropic_federation_issuer.github[0].id
}

# Only a push to the main branch of the agents' repository gets a token, for this workspace only.
# The rule matches claims rather than the subject, which GitHub writes in more than one format.
resource "anthropic_federation_rule" "deploy" {
  name        = "${var.team}-agents-deploy"
  description = "CI on main deploys the ${var.team} team's agents."
  issuer_id   = local.github_issuer_id

  match = {
    claims = {
      repository_id       = var.github_repository_id
      repository_owner_id = var.github_repository_owner_id
      ref                 = "refs/heads/main"
      event_name          = "push"
    }
  }

  oauth_scope            = "workspace:developer"
  token_lifetime_seconds = 3600
  workspace_id           = anthropic_workspace.team.id

  target = {
    service_account = { service_account_id = anthropic_service_account.ci.id }
  }
}
