# Mockup values. Copy to site.local.tfvars (git-ignored), set the real ones, and pass it:
#   terraform apply -var-file=site.local.tfvars
kubeconfig_path    = "/home/user/.kube/config"
kube_context       = "example-cluster"
namespace          = "demo"
public_name        = "app.example.com"
gateway_image      = "registry.example.com/demo/gateway:0.0.0"
console_image      = "registry.example.com/demo/console:0.0.0"
admin_networks     = ["198.51.100.0/24"]
secrets_dir        = "./secrets.local.d"
cnpg_chart_version = "0.0.0"
