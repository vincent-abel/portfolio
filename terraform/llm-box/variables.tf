# ---- The box ----------------------------------------------------------------------------------

variable "ssh_host" {
  description = "Address Terraform reaches the GPU box at over SSH."
  type        = string
  default     = "192.0.2.10"
}

variable "ssh_port" {
  description = "SSH port of the box; the firewall keeps it open to admin_cidrs."
  type        = number
  default     = 22
}

variable "ssh_user" {
  description = "SSH user: in the docker group, with passwordless sudo for nft and systemctl."
  type        = string
  default     = "deploy"
}

variable "ssh_private_key_path" {
  description = "Private key for the firewall and host-check steps; null uses the SSH agent."
  type        = string
  default     = null
}

# ---- Name and certificate ---------------------------------------------------------------------

variable "domain_name" {
  description = "DNS name of the chat UI, below dns_zone, for example llm.example.com. Let's Encrypt issues the certificate for it."
  type        = string
  default     = "llm.example.com"
}

variable "public_ip" {
  description = "Public IPv4 address that domain_name must resolve to (the box, or the router forwarding 80 and 443 to it)."
  type        = string
  default     = "203.0.113.10"
}

variable "acme_email" {
  description = "Contact address given to Let's Encrypt for expiry notices."
  type        = string
  default     = "admin@example.com"
}

variable "acme_staging" {
  description = "true uses Let's Encrypt's staging CA (untrusted certificates, generous limits) while testing."
  type        = bool
  default     = false
}

# ---- DNS record (optional) --------------------------------------------------------------------

variable "manage_dns" {
  description = "true creates the A record of domain_name through RFC 2136; false: create it yourself (see the dns_record output)."
  type        = bool
  default     = false
}

variable "dns_zone" {
  description = "Zone holding domain_name, with a trailing dot."
  type        = string
  default     = "example.com."
}

variable "dns_server" {
  description = "Primary name server accepting dynamic updates for dns_zone."
  type        = string
  default     = "ns1.example.com"
}

variable "dns_tsig_key_name" {
  description = "TSIG key name, with a trailing dot."
  type        = string
  default     = "terraform.example.com."
}

variable "dns_tsig_algorithm" {
  description = "TSIG algorithm."
  type        = string
  default     = "hmac-sha256"
}

variable "dns_tsig_secret" {
  description = "TSIG secret, base64. Only in site.local.tfvars."
  type        = string
  default     = ""
  sensitive   = true
}

variable "dns_ttl" {
  description = "TTL of the record, in seconds."
  type        = number
  default     = 300
}

# ---- Firewall ---------------------------------------------------------------------------------

variable "admin_cidrs" {
  description = "Networks allowed to reach SSH (IPv4 and IPv6 CIDRs)."
  type        = list(string)
  default     = ["198.51.100.0/24"]
}

variable "web_cidrs" {
  description = "Networks allowed to reach HTTPS. Let's Encrypt validates over port 80 from unpublished addresses, so 80 stays open to all while web_cidrs narrows 443."
  type        = list(string)
  default     = ["0.0.0.0/0", "::/0"]
}

variable "firewall_rollback_seconds" {
  description = "A new ruleset is undone after this many seconds unless Terraform reconnects over SSH through it first."
  type        = number
  default     = 120
}

# ---- Inference engine -------------------------------------------------------------------------

variable "engine" {
  description = "Inference engine: vllm (safetensors models from Hugging Face, best throughput) or llamacpp (GGUF quantized models, smaller GPUs)."
  type        = string
  default     = "vllm"
  validation {
    condition     = contains(["vllm", "llamacpp"], var.engine)
    error_message = "engine must be vllm or llamacpp."
  }
}

variable "model" {
  description = "vllm: a Hugging Face model id (org/name). llamacpp: a Hugging Face GGUF repo with its quantization (org/name-GGUF:Q4_K_M)."
  type        = string
  default     = "example-org/example-model"
}

variable "served_model_name" {
  description = "Name the API and the UI show for the model."
  type        = string
  default     = "local-llm"
}

variable "max_context" {
  description = "Context length in tokens; lower it when the model and its cache do not fit in GPU memory."
  type        = number
  default     = 8192
}

variable "gpu_memory_fraction" {
  description = "vllm only: share of GPU memory it may take."
  type        = number
  default     = 0.90
}

variable "engine_extra_args" {
  description = "More command-line arguments for the engine."
  type        = list(string)
  default     = []
}

variable "hf_token" {
  description = "Hugging Face token, for gated models. Only in site.local.tfvars."
  type        = string
  default     = ""
  sensitive   = true
}

variable "models_dir" {
  description = "Directory on the box where downloaded models are kept (a fast disk with room for them)."
  type        = string
  default     = "/srv/llm/models"
}

# ---- Images (pin them to tested versions) -----------------------------------------------------

variable "vllm_image" {
  type    = string
  default = "vllm/vllm-openai:latest"
}

variable "llamacpp_image" {
  type    = string
  default = "ghcr.io/ggml-org/llama.cpp:server-cuda"
}

variable "webui_image" {
  type    = string
  default = "ghcr.io/open-webui/open-webui:main"
}

variable "caddy_image" {
  type    = string
  default = "caddy:2"
}

# ---- Web UI -----------------------------------------------------------------------------------

variable "webui_signup" {
  description = "true lets visitors create accounts (as pending, until an admin approves them). The first account created is the admin."
  type        = bool
  default     = false
}
