resource "docker_image" "mlflow" {
  name         = var.mlflow_image
  keep_locally = true
}

# Runs, parameters, metrics and artifacts (checkpoints, plots, eval results).
resource "docker_volume" "mlflow" {
  name = "mlflow-data"
}

# Experiment tracking for training runs: a training script on the box logs to
# http://127.0.0.1:5000 (MLFLOW_TRACKING_URI), and the UI shows its curves live.
resource "docker_container" "mlflow" {
  name    = "mlflow"
  image   = docker_image.mlflow.image_id
  restart = "unless-stopped"
  command = [
    "mlflow", "server",
    "--host", "0.0.0.0",
    "--port", tostring(local.ports.mlflow),
    "--backend-store-uri", "sqlite:////mlflow/mlflow.db",
    "--artifacts-destination", "/mlflow/artifacts",
    "--serve-artifacts",
  ]

  ports {
    internal = local.ports.mlflow
    external = local.ports.mlflow
    ip       = "127.0.0.1"
  }

  volumes {
    volume_name    = docker_volume.mlflow.name
    container_path = "/mlflow"
  }

  security_opts = ["no-new-privileges:true"]
  log_driver    = "json-file"
  log_opts      = local.log_opts
}
