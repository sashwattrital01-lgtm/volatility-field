"""Fixed split, point-in-time features and a pooled neural net for IV changes."""

import numpy as np
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .surface import X, Y

SPLIT = "2022-01-01"
SEED = 314159
EPOCHS = 36
ATM = len(X) // 2
FEATURES = [
    "iv",
    "moneyness",
    "log_tenor",
    "smile",
    "term",
    "change_1",
    "change_5",
    "spot_return",
    "session_gap",
    "missing_lag_1",
    "missing_lag_5",
    "missing_spot",
]


def features(dates, cube, returns):
    """End-of-session features. Only the published calendar looks ahead."""
    sessions = dates.astype("datetime64[D]")
    gap = np.diff(sessions).astype(float)
    lag1 = np.full_like(cube, np.nan)
    lag5 = np.full_like(cube, np.nan)
    lag1[1:] = cube[:-1]
    lag5[5:] = cube[:-5]
    smile = cube - cube[:, :, ATM, None]
    term = cube[:, 0, ATM] - cube[:, -1, ATM]
    values = np.broadcast_arrays(
        cube,
        X,
        np.log(Y)[:, None],
        smile,
        term[:, None, None],
        cube - lag1,
        cube - lag5,
        returns[:, None, None],
        np.r_[gap, 0][:, None, None],
        np.isnan(lag1),
        np.isnan(lag5),
        np.isnan(returns)[:, None, None],
    )
    return np.nan_to_num(np.stack(values, axis=-1))


def split(dates, cube):
    """Indices refer to forecast origins, never crossing a missing session or split."""
    if not np.all(dates[1:] > dates[:-1]):
        raise ValueError("Expected strictly increasing dates")
    observed = np.isfinite(cube)
    paired = (observed[1:] & observed[:-1]).any(axis=(1, 2))
    train = np.flatnonzero(paired & (dates[1:] < SPLIT))
    test = np.flatnonzero(paired & (dates[:-1] >= SPLIT))
    if not len(train) or not len(test):
        raise ValueError("Both pre-2022 and 2022 pairs required")
    return train, test


def predict(features, parameters):
    """Portable, pickle-free forward pass for the trained two-hidden-layer net."""
    h = (features - parameters["mean"]) / parameters["scale"]
    for i in range(2):
        h = np.tanh(h @ parameters[f"W{i}"] + parameters[f"b{i}"])
    return (h @ parameters["W2"] + parameters["b2"]).squeeze(-1)


def fit(dates, cube, returns):
    train, test = split(dates, cube)
    inputs = features(dates, cube, returns)
    delta = cube[train + 1] - cube[train]
    mask = np.isfinite(delta)
    scaler = StandardScaler()
    x = scaler.fit_transform(inputs[train][mask])
    # Robust training target in vol points. Evaluation uses all uncapped changes.
    y = delta[mask].clip(-5, 5)
    net = MLPRegressor(
        hidden_layer_sizes=(16, 8),
        activation="tanh",
        solver="adam",
        batch_size=512,
        learning_rate_init=0.002,
        alpha=0.5,
        random_state=SEED,
    )
    with threadpool_limits(limits=1):
        for _ in range(EPOCHS):
            net.partial_fit(x, y)
        parameters = {
            "mean": scaler.mean_,
            "scale": scaler.scale_,
            "names": np.array(FEATURES),
        }
        for i, (w, b) in enumerate(zip(net.coefs_, net.intercepts_)):
            parameters[f"W{i}"] = w
            parameters[f"b{i}"] = b
        # Forecast every cell seen at the origin, independently of target coverage.
        prediction = cube[test] + predict(inputs[test], parameters)
    if np.nanmin(prediction) <= 0 or not np.array_equal(
        np.isfinite(prediction), np.isfinite(cube[test])
    ):
        raise ValueError("Invalid model output")
    training = {
        "seed": SEED,
        "epochs": EPOCHS,
        "training_cells": int(mask.sum()),
        "train_pairs": len(train),
        "first_origin": str(dates[train[0]]),
        "last_label": str(dates[train[-1] + 1]),
        "first_test_origin": str(dates[test[0]]),
        "last_test_label": str(dates[test[-1] + 1]),
        "test_pairs": len(test),
        "loss_by_epoch": np.round(net.loss_curve_, 7).tolist(),
    }
    return parameters, test, np.round(prediction, 5), training


def score(actual, forecast, baseline):
    """Equal weights for paired cells, including only the same samples for each model."""
    paired = np.isfinite(actual) & np.isfinite(baseline) & np.isfinite(forecast)
    count = int(paired.sum())
    scores = {"count": count, "coverage_pct": round(100 * count / paired.size, 4)}
    for name, estimate in (("mlp", forecast), ("persistence", baseline)):
        err = (estimate - actual)[paired]
        scores[name] = {
            "mae": round(float(np.abs(err).mean()), 6) if count else None,
            "rmse": round(float(np.sqrt(np.mean(err**2))), 6) if count else None,
        }
    return scores


def evaluate(cube, test, prediction):
    actual, baseline = cube[test + 1], cube[test]
    scores = score(actual, prediction, baseline)
    scores["by_tenor"] = [
        {"days": int(d), **score(actual[:, j], prediction[:, j], baseline[:, j])}
        for j, d in enumerate(Y)
    ]
    return scores
