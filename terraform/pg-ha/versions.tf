# A highly available two-tier app on Kubernetes with a synchronous PostgreSQL cluster, declared
# entirely in Terraform. Mockup: the gateway and console images and settings are placeholders.
terraform {
  required_version = ">= 1.6"

  required_providers {
    helm = {
      source  = "hashicorp/helm"
      version = "~> 3.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.36"
    }
  }

  # The state holds the Secrets below in clear. Keep it in an encrypted backend with restricted
  # access, declared in a git-ignored backend.local.tf, for example:
  #   terraform { backend "s3" { bucket = "tfstate-example" key = "pg-ha/terraform.tfstate" encrypt = true } }
}

provider "helm" {
  kubernetes = {
    config_path    = var.kubeconfig_path
    config_context = var.kube_context
  }
}

provider "kubernetes" {
  config_path    = var.kubeconfig_path
  config_context = var.kube_context
}
