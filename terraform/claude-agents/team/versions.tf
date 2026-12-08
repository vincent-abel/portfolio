# The team's place in the Claude organization: a workspace with a spend limit, and the CI identity
# that deploys the team's agents into it. Applied by an organization admin, at a terminal:
#   ant auth login --profile admin --scope org:admin
# The agents themselves live in ../agent, applied by CI with a credential for this workspace only.
terraform {
  required_version = ">= 1.11"

  required_providers {
    anthropic = {
      source  = "anthropics/anthropic"
      version = "~> 0.1"
    }
  }

  # The state holds the organization's workspace, service account and federation IDs: keep it in
  # an encrypted backend, declared in a git-ignored backend.local.tf.
}

# Every plan checks that the signed-in admin belongs to this organization, and stops otherwise.
provider "anthropic" {
  organization_id = var.organization_id
  profile         = "admin"
}
