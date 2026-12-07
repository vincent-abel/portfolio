# Mockup values. Copy to site.local.tfvars (git-ignored), set the real ones, and pass it:
#   terraform apply -var-file=site.local.tfvars
ssh_host    = "192.0.2.10"
ssh_user    = "deploy"
admin_cidrs = ["198.51.100.0/24"]

domain_name = "llm.example.com"
public_ip   = "203.0.113.10"
acme_email  = "admin@example.com"
# acme_staging = true   # while testing

engine            = "vllm"
model             = "example-org/example-model"
served_model_name = "local-llm"
max_context       = 8192
models_dir        = "/srv/llm/models"
# hf_token        = "hf_..."   # gated models only

# manage_dns         = true
# dns_zone           = "example.com."
# dns_server         = "ns1.example.com"
# dns_tsig_key_name  = "terraform.example.com."
# dns_tsig_secret    = "base64 secret"
