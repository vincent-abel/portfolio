# ---- Where -------------------------------------------------------------------------------------

variable "organization_id" {
  description = "UUID of the Claude organization."
  type        = string
}

variable "workspace_id" {
  description = "The team's workspace, from ../team: terraform output -raw workspace_id"
  type        = string
}

# ---- What it reviews ---------------------------------------------------------------------------

variable "repository_url" {
  description = "GitHub repository the agent reviews, cloned into each session."
  type        = string
  default     = "https://github.com/example-org/infrastructure"
}

variable "repository_branch" {
  type    = string
  default = "main"
}

variable "github_token" {
  description = "Read-only token for a private repository; leave unset for a public one. Never stored."
  type        = string
  default     = null
  sensitive   = true
  ephemeral   = true
}

variable "github_token_version" {
  description = "Raise by one whenever github_token changes: Terraform can't see a value it never stores."
  type        = number
  default     = 1
}

# ---- Where it reports --------------------------------------------------------------------------

variable "chat_api_host" {
  description = "Host of the chat API the agent posts its summary to."
  type        = string
  default     = "chat.example.com"
}

variable "chat_channel" {
  type    = string
  default = "infra-review"
}

variable "chat_api_token" {
  description = "Bot token for the chat API. Never stored: Anthropic substitutes it at egress."
  type        = string
  sensitive   = true
  ephemeral   = true
}

variable "chat_api_token_version" {
  description = "Raise by one whenever chat_api_token changes."
  type        = number
  default     = 1
}

# ---- How and when ------------------------------------------------------------------------------

variable "model" {
  type    = string
  default = "claude-opus-5-5"
}

variable "schedule" {
  description = "When the review runs: 5-field cron and IANA time zone."
  type = object({
    cron     = string
    timezone = string
  })
  default = {
    cron     = "0 7 * * 1-5" # weekdays, 07:00
    timezone = "Europe/Paris"
  }
}

variable "session_budget_usd" {
  description = "Hard ceiling on what one review session may cost, at list price."
  type        = number
  default     = 5

  validation {
    condition     = var.session_budget_usd > 0 && floor(var.session_budget_usd) == var.session_budget_usd
    error_message = "Use a whole number of dollars above zero."
  }
}
