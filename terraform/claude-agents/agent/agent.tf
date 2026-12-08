# The reviewer: model, instructions and tools. Every change publishes a new agent version, and
# the deployment pins the version this apply produced.
resource "anthropic_beta_agent" "reviewer" {
  name        = "infra-reviewer"
  description = "Reviews the infrastructure repository and posts a prioritised list of findings."

  model = {
    id     = var.model
    effort = "high"
  }

  system = templatefile("${path.module}/prompts/system.md.tftpl", {
    chat_api_host = var.chat_api_host
    chat_channel  = var.chat_channel
  })

  tools = [
    {
      agent_toolset_20260401 = {
        # Sessions run unattended, so no call waits for a human: the sandbox and its egress list
        # are the boundary. The repository is a fresh clone per session, so edits go nowhere.
        default_config = {
          enabled           = true
          permission_policy = "always_allow"
        }
        configs = [
          { web_search = { enabled = false } },
          { web_fetch = { enabled = false } },
        ]
      }
    },
  ]

  metadata = {
    managed-by = "terraform"
  }
}
