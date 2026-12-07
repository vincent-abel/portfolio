# Mockup values. Copy to site.local.tfvars (git-ignored), set the real ones, and pass it:
#   terraform apply -var-file=site.local.tfvars
ssh_host               = "192.0.2.10"
ssh_user               = "deploy"
box_name               = "gpu-box-1"
retention              = "30d"
training_stall_alert   = true   # false on a box that only serves inference
disk_alert_mountpoints = ["/", "/srv"]
# alert_webhook_url    = "https://hooks.example.com/services/T000/B000/XXXX"
