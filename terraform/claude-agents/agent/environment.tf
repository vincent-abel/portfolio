# The container each session runs in. Outbound traffic is limited to the package registries (to
# install the linters below) and the chat API: the agent can't send the code anywhere else.
resource "anthropic_beta_environment" "review" {
  name        = "infra-review"
  description = "Linters for Terraform, Kubernetes YAML and shell; egress to the chat API only."

  config = {
    cloud = {
      networking = {
        limited = {
          allow_package_managers = true
          allowed_hosts          = [var.chat_api_host]
        }
      }
      packages = {
        apt = ["shellcheck"]
        pip = ["checkov", "yamllint"]
      }
    }
  }
}
