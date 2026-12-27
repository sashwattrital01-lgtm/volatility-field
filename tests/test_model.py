import json

import numpy as np
import pytest

from engine.build import summarize
from engine.model import FEATURES, evaluate, features, predict, score, split
from engine.source import DATA, DIGEST, sessions
from engine.surface import X, Y


@pytest.fixture(scope="module")
def bundle():
    with np.load(DATA / "grid.npz") as grid, np.load(DATA / "backtest.npz") as backtest:
        return {
            **grid,
            **backtest,
            "report": json.loads((DATA / "evaluation.json").read_text()),
        }


def test_grid_and_eda_reconcile(bundle):
    dates, cube, report = bundle["dates"], bundle["cube"], bundle["report"]
    assert dates.tolist() == list(sessions())
    assert cube.shape == (len(dates), len(Y), len(X))
    assert np.nanmin(cube) > 0 and np.nanmax(cube) < 300
    assert summarize(dates, cube) == report["eda"]
    source = report["source"]
    assert source["sha256"] == DIGEST
    assert source["local_rows"] == sum(
        source[k]
        for k in (
            "inversions",
            "out_of_bounds",
            "rejected_otm_quotes",
            "rows_without_forward",
        )
    )
    assert source["max_price_residual_per_forward"] < 1e-8
    assert dates[np.isnan(cube).all(axis=(1, 2))].tolist() == source["absent_sessions"]


def test_chronological_holdout_and_training_only_scaling(bundle):
    dates, cube = bundle["dates"], bundle["cube"]
    train, test = split(dates, cube)
    assert dates[train[-1] + 1] < "2022-01-01" <= dates[test[0]]
    np.testing.assert_array_equal(test, bundle["origins"])
    assert "2022-05-10" not in dates[test]
    cells = np.isfinite(cube[train + 1] - cube[train])
    assert cells.sum() == bundle["report"]["training"]["training_cells"]
    xt = features(dates, cube, bundle["returns"])[train][cells]
    with np.load(DATA / "model.npz") as model:
        np.testing.assert_allclose(model["mean"], xt.mean(axis=0), atol=1e-10)
        np.testing.assert_allclose(model["scale"], xt.std(axis=0), atol=1e-10)
    with pytest.raises(ValueError, match="increasing"):
        split(dates[::-1], cube)


def test_future_mutation_does_not_change_features(bundle):
    dates, cube, returns = (
        bundle["dates"],
        bundle["cube"].copy(),
        bundle["returns"].copy(),
    )
    x = features(dates, cube, returns)
    cut = bundle["origins"][25] + 1
    cube[cut:] = 88
    returns[cut:] = 999
    mutated = features(dates, cube, returns)
    np.testing.assert_array_equal(x[:cut], mutated[:cut])
    assert not np.array_equal(x[cut:], mutated[cut:])


def test_exported_weights_reproduce_entire_holdout(bundle):
    idx = bundle["origins"]
    cube = bundle["cube"]
    inputs = features(bundle["dates"], cube, bundle["returns"])[idx]
    with np.load(DATA / "model.npz") as model:
        assert model["names"].tolist() == FEATURES
        assert model["W0"].shape == (len(FEATURES), 16)
        forecast = cube[idx] + predict(inputs, model)
    np.testing.assert_allclose(
        forecast, bundle["forecast"], rtol=0, atol=0.000006, equal_nan=True
    )
    np.testing.assert_array_equal(np.isfinite(forecast), np.isfinite(cube[idx]))
    assert np.any(np.isfinite(forecast) & np.isnan(cube[idx + 1]))


def test_holdout_errors_recomputed_on_identical_masks(bundle):
    cube, idx, forecast = bundle["cube"], bundle["origins"], bundle["forecast"]
    metrics = evaluate(cube, idx, forecast)
    assert metrics == bundle["report"]["holdout"]
    assert sum(s["count"] for s in metrics["by_tenor"]) == metrics["count"]
    for name, estimate in (("mlp", forecast), ("persistence", cube[idx])):
        delta = estimate - cube[idx + 1]
        assert metrics[name]["mae"] == pytest.approx(
            np.nanmean(np.abs(delta)), abs=1e-6
        )
        assert metrics[name]["rmse"] == pytest.approx(
            np.sqrt(np.nanmean(delta**2)), abs=1e-6
        )
    assert all(t["mlp"]["mae"] > t["persistence"]["mae"] for t in metrics["by_tenor"])


def test_score_empty_and_common_support():
    result = score(
        np.array([12.0, 14.0, 15.0]),
        np.array([10.0, 13.0, np.nan]),
        np.array([11.0, np.nan, 20.0]),
    )
    assert result["count"] == 1
    assert result["mlp"]["mae"] == 2
    assert result["persistence"]["mae"] == 1
    assert score(np.array([np.nan]), np.zeros(1), np.ones(1))["mlp"]["mae"] is None
