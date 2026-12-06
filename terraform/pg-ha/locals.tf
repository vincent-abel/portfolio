locals {
  labels      = { "app.kubernetes.io/part-of" = "demo" }
  gateway_sel = { "app.kubernetes.io/name" = "gateway" }
  pg_name     = "pg"

  # Pods with this label may reach PostgreSQL (network.tf).
  pg_client = { "demo/postgres-client" = "true" }

  # Run as uid 999, read-only, with no capability: the pod and container security contexts.
  uid = 999

  # The apps refuse key files not owned by their account with mode 0600; Secret volumes are owned
  # by root. The init container copies them into memory volumes with the right owner and mode.
  copy_keys = <<-EOT
    umask 077
    install -m 0600 /in/gateway/secrets.key /run/app/gateway/secrets.key
    install -m 0600 /in/gateway/tls.key /run/app/gateway/tls.key
    install -m 0644 /in/gateway/tls.crt /run/app/gateway/tls.crt
    install -m 0600 /in/postgres/password /run/app/gateway/postgresql.password
    install -m 0644 /in/postgres-ca/ca.crt /run/app/gateway/postgresql-ca.pem
    if [ -d /run/app/console ]; then install -m 0600 /in/console/csrf.key /run/app/console/csrf.key; fi
  EOT
}
