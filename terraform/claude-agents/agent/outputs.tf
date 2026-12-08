output "agent_id" {
  value = anthropic_beta_agent.reviewer.id
}

output "agent_version" {
  description = "The version the schedule runs."
  value       = anthropic_beta_agent.reviewer.version
}

output "environment_id" {
  value = anthropic_beta_environment.review.id
}

output "deployment_id" {
  value = anthropic_beta_deployment.nightly_review.id
}

output "next_runs" {
  description = "The next scheduled reviews."
  value       = anthropic_beta_deployment.nightly_review.schedule.cron.upcoming_runs_at
}
