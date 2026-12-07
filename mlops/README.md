# MLOps: a training pipeline tracked in MLflow

A small classification model (scikit-learn wine dataset) taken through the steps
a production ML pipeline needs: data validation, training, evaluation, model
registry and a promotion rule. The same steps run two ways: as a plain Python
command against an MLflow server, and as a Kubeflow pipeline.

The model is deliberately simple. The point is the plumbing around it.

## What it does

1. **Validate the data** (`src/pipeline/data.py`). Schema, row count, nulls,
   value ranges and label set are checked before anything is trained. A bad
   batch stops the run with a message that names the problem.
2. **Train and evaluate** (`src/pipeline/model.py`). A scaler plus a logistic
   regression or a random forest, scored on a held-out split (accuracy, macro F1).
3. **Track** (`src/pipeline/run.py`). Each run logs its parameters, metrics, a
   digest of the dataset and the model with its input signature, so any model
   in the registry can be traced back to the code, data and settings that made it.
4. **Register and promote** (`src/pipeline/registry.py`). Every trained model
   becomes a new version in the registry. It gets the `champion` alias only if
   its F1 clears a floor and beats the current champion. Consumers load
   `models:/wine-classifier@champion` and never pin a version number.

## Layout

| Path | Contents |
| --- | --- |
| `src/pipeline/` | The pipeline steps and the `mlops-train` command |
| `tests/` | End-to-end runs against a throwaway MLflow store, validation cases, Kubeflow compilation |
| `compose/` | MLflow server with Postgres (runs, registry) and MinIO (artifacts) |
| `kubeflow/pipeline.py` | The same steps as a Kubeflow Pipelines (KFP v2) definition |
| `Dockerfile` | Image every Kubeflow step runs in |

## Run it

Locally, with a SQLite store in the current directory:

```bash
uv sync
uv run mlops-train                      # logistic regression, becomes champion
uv run mlops-train --model-type forest  # registered, promoted only if better
uv run mlops-train --c 0.0001           # under the F1 floor: registered, not promoted
uv run mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Against the MLflow stack:

```bash
cd compose
cp mlflow.env.example mlflow.local.env   # then set real passwords
docker compose up -d --build
cd ..
MLFLOW_TRACKING_URI=http://127.0.0.1:5000 uv run mlops-train
```

Serve the current champion over HTTP:

```bash
MLFLOW_TRACKING_URI=http://127.0.0.1:5000 \
  uv run mlflow models serve -m models:/wine-classifier@champion -p 5001 --env-manager local
```

Compile the Kubeflow pipeline, with the image pushed to a registry the cluster can pull from:

```bash
uv run python kubeflow/pipeline.py --image <registry>/mlops-pipeline:0.1.0
```

The output, `kubeflow/pipeline.yaml`, is uploaded in the Kubeflow Pipelines UI
or submitted with the `kfp` client. The `tracking_uri` parameter points the
steps at an MLflow server reachable from the cluster.

## Notes

- **Model files and trust.** MLflow 3 saves scikit-learn models with skops,
  which refuses to load types it does not know. Tree models store their nodes in
  a type that can be abused by a crafted file, so the forest model lists it
  explicitly as trusted. We only load models this pipeline wrote.
- **Why aliases.** Stages (Staging, Production) are deprecated in MLflow.
  An alias moves from one version to another without touching the code that
  loads the model, and rolling back means moving the alias back.
- **Why the same code in Kubeflow.** The components import the `pipeline`
  package from the image rather than carrying their own copy. One
  implementation, two orchestrators.

## Validation

`uv run pytest` runs the pipeline end to end against a temporary MLflow store
and checks that the first good model is promoted and can be loaded through the
alias and used for predictions, that a weak model is registered but not
promoted, that the random forest saves with its trusted type, that each data
rule rejects a bad batch, and that the Kubeflow pipeline compiles with both
steps, in order, on the requested image. CI runs these tests, `ruff`, and
`docker compose config` on the stack.

The MLflow stack and the Kubeflow pipeline have not been run on a cluster yet.
