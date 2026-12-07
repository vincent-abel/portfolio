import importlib.util
from pathlib import Path

import yaml

SPEC = importlib.util.spec_from_file_location(
    "kfp_pipeline", Path(__file__).parents[1] / "kubeflow" / "pipeline.py"
)
kfp_pipeline = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(kfp_pipeline)


def test_pipeline_compiles_with_both_steps_on_the_given_image(tmp_path):
    output = tmp_path / "pipeline.yaml"
    kfp_pipeline.compile_pipeline("registry.example.com/mlops-pipeline:test", str(output))
    spec = yaml.safe_load(output.read_text())
    tasks = spec["root"]["dag"]["tasks"]
    assert set(tasks) == {"prepare-data", "train-and-register"}
    assert "prepare-data" in tasks["train-and-register"]["dependentTasks"]
    images = {
        executor["container"]["image"] for executor in spec["deploymentSpec"]["executors"].values()
    }
    assert images == {"registry.example.com/mlops-pipeline:test"}
