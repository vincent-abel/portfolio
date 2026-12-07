"""The same training steps as a Kubeflow pipeline (KFP v2).

Each step runs in the image built from ../Dockerfile, so the components import the
`pipeline` package instead of copying its code. Compile with:

    uv run python kubeflow/pipeline.py --image <registry>/mlops-pipeline:0.1.0
"""

import argparse
import os

from kfp import compiler, dsl

DEFAULT_IMAGE = os.environ.get("PIPELINE_IMAGE", "localhost:5001/mlops-pipeline:0.1.0")


def build_pipeline(image: str):
    @dsl.component(base_image=image)
    def prepare_data(train_set: dsl.Output[dsl.Dataset], test_set: dsl.Output[dsl.Dataset]):
        from pipeline import data

        parts = data.split(data.validate(data.load_raw()))
        parts.train.to_csv(train_set.path, index=False)
        parts.test.to_csv(test_set.path, index=False)

    @dsl.component(base_image=image)
    def train_and_register(
        train_set: dsl.Input[dsl.Dataset],
        test_set: dsl.Input[dsl.Dataset],
        tracking_uri: str,
        model_name: str,
        model_type: str,
        min_f1: float,
    ) -> str:
        import mlflow
        import pandas as pd
        from mlflow.models import infer_signature

        from pipeline import model, registry
        from pipeline.data import LABEL
        from pipeline.run import TRUSTED_TYPES

        train, test = pd.read_csv(train_set.path), pd.read_csv(test_set.path)
        mlflow.set_tracking_uri(tracking_uri)
        mlflow.set_experiment(model_name)
        with mlflow.start_run():
            mlflow.log_params({"model_type": model_type, "orchestrator": "kubeflow"})
            fitted = model.train(model.build(model_type), train)
            metrics = model.evaluate(fitted, test)
            mlflow.log_metrics(metrics)
            features = train.drop(columns=[LABEL])
            info = mlflow.sklearn.log_model(
                fitted,
                name="model",
                signature=infer_signature(features, fitted.predict(features)),
                registered_model_name=model_name,
                skops_trusted_types=TRUSTED_TYPES.get(model_type),
            )
        version = str(info.registered_model_version)
        promoted = registry.promote_if_better(
            mlflow.MlflowClient(), model_name, version, metrics[registry.METRIC], min_f1
        )
        return f"version {version}, f1 {metrics['f1_macro']:.3f}, promoted {promoted}"

    @dsl.pipeline(name="wine-classifier", description="Validate, train, register, promote")
    def training_pipeline(
        tracking_uri: str = "http://mlflow.mlflow.svc.cluster.local:5000",
        model_name: str = "wine-classifier",
        model_type: str = "logreg",
        min_f1: float = 0.9,
    ):
        prepared = prepare_data()
        train_and_register(
            train_set=prepared.outputs["train_set"],
            test_set=prepared.outputs["test_set"],
            tracking_uri=tracking_uri,
            model_name=model_name,
            model_type=model_type,
            min_f1=min_f1,
        )

    return training_pipeline


def compile_pipeline(image: str, output: str) -> None:
    compiler.Compiler().compile(build_pipeline(image), output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--image", default=DEFAULT_IMAGE, help="env PIPELINE_IMAGE")
    parser.add_argument("--output", default="kubeflow/pipeline.yaml")
    args = parser.parse_args()
    compile_pipeline(args.image, args.output)
    print(f"compiled to {args.output}")
