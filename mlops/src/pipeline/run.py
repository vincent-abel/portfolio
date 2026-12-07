"""Run the whole pipeline once: validate, train, evaluate, register, promote."""

import argparse
import hashlib
import os

import mlflow
from mlflow import MlflowClient
from mlflow.models import infer_signature

from pipeline import data, model, registry

DEFAULT_TRACKING_URI = "sqlite:///mlflow.db"

# MLflow saves scikit-learn models with skops, which refuses unknown types on load.
# Tree models need their node storage type allowed explicitly; we built these files ourselves.
TRUSTED_TYPES = {"forest": ["sklearn.tree._tree.Tree"]}


def dataset_digest(frame) -> str:
    return hashlib.sha256(frame.to_csv(index=False).encode()).hexdigest()[:16]


def run(
    tracking_uri: str,
    experiment: str,
    model_name: str,
    model_type: str,
    n_estimators: int,
    c: float,
    min_f1: float,
    seed: int = 42,
) -> dict:
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment)

    frame = data.validate(data.load_raw())
    parts = data.split(frame, seed=seed)
    params = {"model_type": model_type, "n_estimators": n_estimators, "c": c, "seed": seed}

    with mlflow.start_run() as active:
        mlflow.log_params(params)
        mlflow.set_tag("dataset_digest", dataset_digest(frame))
        mlflow.log_metric("train_rows", len(parts.train))

        fitted = model.train(
            model.build(model_type, seed=seed, n_estimators=n_estimators, c=c), parts.train
        )
        metrics = model.evaluate(fitted, parts.test)
        mlflow.log_metrics(metrics)

        features = parts.train.drop(columns=[data.LABEL])
        info = mlflow.sklearn.log_model(
            fitted,
            name="model",
            signature=infer_signature(features, fitted.predict(features)),
            input_example=features.head(3),
            registered_model_name=model_name,
            skops_trusted_types=TRUSTED_TYPES.get(model_type),
        )

    client = MlflowClient()
    version = str(info.registered_model_version)
    promoted = registry.promote_if_better(
        client, model_name, version, metrics[registry.METRIC], min_f1
    )
    return {
        "run_id": active.info.run_id,
        "version": version,
        "metrics": metrics,
        "promoted": promoted,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tracking-uri",
        default=os.environ.get("MLFLOW_TRACKING_URI", DEFAULT_TRACKING_URI),
        help="MLflow tracking server or local store (env MLFLOW_TRACKING_URI)",
    )
    parser.add_argument("--experiment", default="wine-classifier")
    parser.add_argument("--model-name", default="wine-classifier")
    parser.add_argument("--model-type", choices=model.MODEL_TYPES, default="logreg")
    parser.add_argument("--n-estimators", type=int, default=200)
    parser.add_argument("--c", type=float, default=1.0)
    parser.add_argument("--min-f1", type=float, default=0.9)
    args = parser.parse_args()
    result = run(
        args.tracking_uri,
        args.experiment,
        args.model_name,
        args.model_type,
        args.n_estimators,
        args.c,
        args.min_f1,
    )
    print(result)


if __name__ == "__main__":
    main()
