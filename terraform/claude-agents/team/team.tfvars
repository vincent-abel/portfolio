# Mockup values. Copy to team.local.tfvars (git-ignored), set the real ones, and pass it:
#   terraform apply -var-file=team.local.tfvars
organization_id            = "00000000-0000-0000-0000-000000000000"
team                       = "infra"
monthly_spend_limit_usd    = 300
github_repository_id       = "100000001"
github_repository_owner_id = "100000002"
github_issuer_exists       = false
