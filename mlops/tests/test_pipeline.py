import mlflow
import pytest

from pipeline import data
from pipeline.run import run


@pytest.fixture
def tracking_uri(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return f"sqlite:///{tmp_path / 'mlflow.db'}"


def train(uri, **overrides):
    args = {
        "tracking_uri": uri,
        "experiment": "test",
        "model_name": "wine-test",
        "model_type": "logreg",
        "n_estimators": 50,
        "c": 1.0,
        "min_f1": 0.9,
    }
    args.update(overrides)
    return run(**args)


def test_first_good_model_becomes_champion_and_serves(tracking_uri):
    result = train(tracking_uri)
    assert result["promoted"]
    champion = mlflow.pyfunc.load_model("models:/wine-test@champion")
    sample = data.load_raw().drop(columns=[data.LABEL]).head(5)
    assert len(champion.predict(sample)) == 5


def test_model_below_floor_is_registered_but_not_promoted(tracking_uri):
    first = train(tracking_uri)
    weak = train(tracking_uri, c=0.0001)
    assert weak["metrics"]["f1_macro"] < 0.9
    assert not weak["promoted"]
    client = mlflow.MlflowClient()
    champion = client.get_model_version_by_alias("wine-test", "champion")
    assert str(champion.version) == first["version"]


def test_forest_model_logs_with_trusted_tree_type(tracking_uri):
    result = train(tracking_uri, model_type="forest")
    assert result["metrics"]["f1_macro"] >= 0.9


def test_validation_rejects_bad_data():
    frame = data.load_raw()
    with pytest.raises(data.DataValidationError, match="missing columns"):
        data.validate(frame.drop(columns=["alcohol"]))
    with pytest.raises(data.DataValidationError, match="null values"):
        data.validate(frame.assign(alcohol=None))
    with pytest.raises(data.DataValidationError, match="negative values"):
        data.validate(frame.assign(alcohol=-1.0))
    with pytest.raises(data.DataValidationError, match="unknown labels"):
        data.validate(frame.assign(label=7))
    with pytest.raises(data.DataValidationError, match="rows"):
        data.validate(frame.head(10))
