variable "organization_id" {
  description = "UUID of the Claude organization, from the Console settings or `ant auth status`."
  type        = string
}

variable "team" {
  description = "Team slug: names the workspace, the service account and the federation rule."
  type        = string
  default     = "infra"

  validation {
    condition     = can(regex("^[a-z0-9-]{2,40}$", var.team))
    error_message = "Use lowercase letters, digits and hyphens."
  }
}

variable "monthly_spend_limit_usd" {
  description = "Ceiling on the workspace's spend per calendar month, in US dollars."
  type        = number
  default     = 300

  validation {
    condition     = var.monthly_spend_limit_usd > 0 && floor(var.monthly_spend_limit_usd) == var.monthly_spend_limit_usd
    error_message = "Use a whole number of dollars above zero."
  }
}

variable "github_repository_id" {
  description = "Numeric ID of the repository whose CI deploys the agents: gh api repos/OWNER/REPO --jq .id"
  type        = string
}

variable "github_repository_owner_id" {
  description = "Numeric ID of that repository's owner: gh api repos/OWNER/REPO --jq .owner.id"
  type        = string
}

variable "github_issuer_exists" {
  description = "True when the organization already has a GitHub Actions issuer: the rule then uses it instead of creating a second one."
  type        = bool
  default     = false
}
