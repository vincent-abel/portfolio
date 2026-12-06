# Deploys the Kubernetes configuration of ../ on an existing cluster (../README.md, "Terraform").
terraform {
  required_version = ">= 1.6"

  required_providers {
    # The CloudNativePG operator, from its Helm chart.
    helm = {
      source  = "hashicorp/helm"
      version = "~> 3.0"
    }
    # Reads the load balancer address back.
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.36"
    }
    # Builds the Kustomize overlay and applies each object it renders.
    kustomization = {
      source  = "kbst/kustomization"
      version = "~> 0.9"
    }
  }

  # The state holds the Secrets the overlay generates (secrets.key, the TLS key, csrf.key): keep it
  # in an encrypted backend with restricted access, set in backend.local.tf (git-ignored), for example:
  #   terraform { backend "s3" { bucket = "tfstate-example" key = "demo/terraform.tfstate" encrypt = true } }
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

provider "kustomization" {
  kubeconfig_path = var.kubeconfig_path
  context         = var.kube_context
}
