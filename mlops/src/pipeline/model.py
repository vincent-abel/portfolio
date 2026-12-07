"""Build, train and score the model."""

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from pipeline.data import LABEL

MODEL_TYPES = ("logreg", "forest")


def build(model_type: str, seed: int = 42, n_estimators: int = 200, c: float = 1.0) -> Pipeline:
    if model_type == "logreg":
        estimator = LogisticRegression(C=c, max_iter=1000, random_state=seed)
    elif model_type == "forest":
        estimator = RandomForestClassifier(n_estimators=n_estimators, random_state=seed)
    else:
        raise ValueError(f"unknown model type {model_type!r}, expected one of {MODEL_TYPES}")
    return make_pipeline(StandardScaler(), estimator)


def train(model: Pipeline, frame: pd.DataFrame) -> Pipeline:
    return model.fit(frame.drop(columns=[LABEL]), frame[LABEL])


def evaluate(model: Pipeline, frame: pd.DataFrame) -> dict[str, float]:
    predicted = model.predict(frame.drop(columns=[LABEL]))
    return {
        "accuracy": float(accuracy_score(frame[LABEL], predicted)),
        "f1_macro": float(f1_score(frame[LABEL], predicted, average="macro")),
    }
