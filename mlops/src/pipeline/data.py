"""Load, validate and split the training data."""

from dataclasses import dataclass

import pandas as pd
from sklearn.datasets import load_wine
from sklearn.model_selection import train_test_split

LABEL = "label"
MIN_ROWS = 100


class DataValidationError(ValueError):
    """The dataset does not match the contract the model was built for."""


@dataclass(frozen=True)
class Split:
    train: pd.DataFrame
    test: pd.DataFrame


def load_raw() -> pd.DataFrame:
    """Return the wine dataset as one frame, features plus a label column."""
    bunch = load_wine(as_frame=True)
    frame = bunch.frame.rename(columns={"target": LABEL})
    return frame


def expected_columns() -> list[str]:
    return [*load_wine().feature_names, LABEL]


def validate(frame: pd.DataFrame) -> pd.DataFrame:
    """Check the schema and basic quality rules; raise before anything is trained."""
    missing = set(expected_columns()) - set(frame.columns)
    if missing:
        raise DataValidationError(f"missing columns: {sorted(missing)}")
    if len(frame) < MIN_ROWS:
        raise DataValidationError(f"only {len(frame)} rows, need at least {MIN_ROWS}")
    nulls = frame.columns[frame.isna().any()].tolist()
    if nulls:
        raise DataValidationError(f"null values in columns: {nulls}")
    features = frame.drop(columns=[LABEL])
    negative = features.columns[(features < 0).any()].tolist()
    if negative:
        raise DataValidationError(f"negative values in columns: {negative}")
    unknown = set(frame[LABEL].unique()) - {0, 1, 2}
    if unknown:
        raise DataValidationError(f"unknown labels: {sorted(unknown)}")
    return frame[expected_columns()]


def split(frame: pd.DataFrame, test_size: float = 0.25, seed: int = 42) -> Split:
    train, test = train_test_split(
        frame, test_size=test_size, random_state=seed, stratify=frame[LABEL]
    )
    return Split(train=train.reset_index(drop=True), test=test.reset_index(drop=True))
