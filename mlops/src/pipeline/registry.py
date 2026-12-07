"""Promotion rules for the model registry."""

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

CHAMPION = "champion"
METRIC = "f1_macro"


def champion_score(client: MlflowClient, name: str) -> float | None:
    """F1 of the version that holds the champion alias, or None if there is none."""
    try:
        version = client.get_model_version_by_alias(name, CHAMPION)
    except MlflowException:
        return None
    return client.get_run(version.run_id).data.metrics[METRIC]


def promote_if_better(
    client: MlflowClient, name: str, version: str, score: float, min_score: float
) -> bool:
    """Give the champion alias to this version if it passes the floor and beats the current one."""
    if score < min_score:
        return False
    current = champion_score(client, name)
    if current is not None and score <= current:
        return False
    client.set_registered_model_alias(name, CHAMPION, version)
    return True
