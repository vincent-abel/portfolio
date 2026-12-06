# Mockup values. Copy to site.local.tfvars (git-ignored), set the real ones, and pass it:
#   terraform plan -var-file=site.local.tfvars
kubeconfig_path    = "/home/user/.kube/config"
kube_context       = "example-cluster"
overlay_path       = "../overlay.local.d"
cnpg_chart_version = "0.0.0"
install_cnpg       = true
