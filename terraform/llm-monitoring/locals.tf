locals {
  # Loopback ports on the box. Prometheus, Alertmanager, Grafana and node exporter use host
  # networking so they reach each other on 127.0.0.1; the others publish on 127.0.0.1 only.
  ports = {
    node_exporter = 9100
    dcgm_exporter = 9400
    prometheus    = 9090
    alertmanager  = 9093
    grafana       = 3000
    mlflow        = 5000
  }

  log_opts = { "max-size" = "20m", "max-file" = "3" }
}
