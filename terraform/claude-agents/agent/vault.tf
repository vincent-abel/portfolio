# The chat token lives in a vault, not in the container: the agent sees only the variable's name,
# and Anthropic swaps in the value on requests to the chat API, in the Authorization header only.
# A prompt-injected agent can't print it or send it to another host.
resource "anthropic_beta_vault" "review" {
  display_name = "infra-review"
}

resource "anthropic_beta_vault_credential" "chat" {
  vault_id     = anthropic_beta_vault.review.id
  display_name = "Chat bot token"

  auth = {
    environment_variable = {
      secret_name = "CHAT_API_TOKEN"

      # Write-only: sent on create or when the version changes, never kept in the state.
      secret_value_wo         = var.chat_api_token
      secret_value_wo_version = var.chat_api_token_version

      injection_location = { header = true }
      networking = {
        limited = { allowed_hosts = [var.chat_api_host] }
      }
    }
  }
}
