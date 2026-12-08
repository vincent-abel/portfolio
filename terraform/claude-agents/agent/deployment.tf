# The schedule: each firing starts a session in the environment, with the repository cloned,
# the vault attached, a spend cap, and the review defined as an outcome. A separate grader checks
# the report against the rubric and sends it back for another pass until it meets it.
resource "anthropic_beta_deployment" "nightly_review" {
  name        = "infra-review-weekdays"
  description = "Weekday morning review of ${var.repository_url}."

  agent = {
    agent = {
      id      = anthropic_beta_agent.reviewer.id
      version = anthropic_beta_agent.reviewer.version
    }
  }

  environment_id = anthropic_beta_environment.review.id
  vault_ids      = [anthropic_beta_vault.review.id]

  schedule = {
    cron = {
      expression = var.schedule.cron
      timezone   = var.schedule.timezone
    }
  }

  budget = {
    limit = {
      max_list_cost = {
        amount   = tostring(var.session_budget_usd * 100) # cents
        currency = "USD"
      }
    }
  }

  resources = [
    {
      github_repository = {
        url        = var.repository_url
        mount_path = "/workspace/repo"
        checkout   = { branch = { name = var.repository_branch } }

        authorization_token_wo         = var.github_token
        authorization_token_wo_version = var.github_token_version
      }
    },
  ]

  initial_events = [
    {
      user_define_outcome = {
        description    = file("${path.module}/prompts/task.md")
        max_iterations = 3
        rubric = {
          text = { content = file("${path.module}/prompts/rubric.md") }
        }
      }
    },
  ]
}
