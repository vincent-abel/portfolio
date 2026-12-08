# A Claude Managed Agent that reviews an infrastructure repository every weekday morning and posts
# its findings to the team's chat. Applied by CI with the service account from ../team, through
# GitHub OIDC: no long-lived key, and a credential that reaches this workspace only.
terraform {
  # 1.11 for write-only arguments: the chat and GitHub tokens never reach the plan or the state.
  required_version = ">= 1.11"

  required_providers {
    anthropic = {
      source  = "anthropics/anthropic"
      version = "~> 0.1"
    }
  }

  # The state holds the agent's prompt and settings, not the tokens: still keep it in an encrypted
  # backend, declared in a git-ignored backend.local.tf.
}

# Managed Agents resources go in the workspace of the credential. Every plan checks that it is
# this organization and this workspace, and stops otherwise.
provider "anthropic" {
  organization_id = var.organization_id
  workspace_id    = var.workspace_id
}
