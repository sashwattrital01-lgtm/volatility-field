"""Read-only research interface. Model fitting and downloads are build-time only."""

import json
from functools import lru_cache

import numpy as np

from .source import DATA, SOURCE

MODELS = {"mlp": "Neural net", "persistence": "Persistence"}
FIELDS = {
    "forecast": "Forecast IV",
    "observed": "Observed IV",
    "error": "Forecast error",
    "change": "Predicted change",
}


@lru_cache(maxsize=1)
def _snapshot():
    with (
        np.load(DATA / "grid.npz", allow_pickle=False) as grid,
        np.load(DATA / "backtest.npz", allow_pickle=False) as test,
    ):
        x, y = grid["x"].tolist(), grid["y"].tolist()
        dates, cube = grid["dates"], grid["cube"]
        indices, forecast = test["origins"], test["forecast"]
    scores = json.loads((DATA / "evaluation.json").read_text(encoding="utf-8"))[
        "holdout"
    ]
    return (
        x,
        y,
        dates[indices].tolist(),
        dates[indices + 1].tolist(),
        cube[indices],
        cube[indices + 1],
        forecast,
        scores,
    )


def _select(key, label, default, choices):
    return {
        "key": key,
        "label": label,
        "type": "select",
        "default": default,
        "options": [{"label": name, "value": value} for value, name in choices.items()],
    }


def catalog():
    _, y, origins, *_ = _snapshot()
    return {
        "title": "Volatility Field",
        "description": "Compare next-session SPY implied volatility forecasts with observed option surfaces in the 2022 holdout.",
        "source": "Kyle Graupe · SPY end-of-day option chains · Kaggle v1 (CC0)",
        "source_url": SOURCE,
        "snapshot": "2020-01-02 to 2022-12-30 · Measured SPY bid and ask quotes",
        "methods": [
            "Infer forwards from nearby put and call midpoints. Invert out-of-the-money quotes with a European Black approximation.",
            "Interpolate total variance across log moneyness and calendar days only where supporting quotes bracket each point.",
            "A two-hidden-layer neural net trained on 2020–21 forecasts changes for the next market session. Persistence carries today's grid forward.",
            "Score both on the same paired 2022 cells. Persistence had lower mean absolute error across all eight maturities.",
        ],
        "controls": [
            _select(
                "date",
                "Forecast origin",
                origins[-1],
                {d: d for d in reversed(origins)},
            ),
            _select("maturity", "Maturity", "30", {str(t): f"{t} days" for t in y}),
            _select("model", "Model", "mlp", MODELS),
            _select("field", "Surface", "forecast", FIELDS),
        ],
    }


def _number(value):
    return round(float(value), 5) if np.isfinite(value) else None


def _mae(errors):
    finite = errors[np.isfinite(errors)]
    return _number(np.abs(finite).mean()) if finite.size else None


def analyze(params):
    x, y, origins, targets, base, actual, forecast, scores = _snapshot()
    choices = {
        "date": origins,
        "maturity": [str(t) for t in y],
        "model": MODELS,
        "field": FIELDS,
    }
    if not isinstance(params, dict) or params.keys() - choices.keys():
        raise ValueError("Expected only date, maturity, model and field.")
    settings = {**{c["key"]: c["default"] for c in catalog()["controls"]}, **params}
    for key, value in settings.items():
        if not isinstance(value, str) or value not in choices[key]:
            raise ValueError(f"Invalid {key}. Choose a listed option.")
    date, days, model, field = (settings[key] for key in choices)
    i, j = origins.index(date), y.index(int(days))
    target = targets[i]
    prior, observed = base[i], actual[i]
    estimate = forecast[i] if model == "mlp" else prior
    error = estimate - observed
    z = {
        "forecast": estimate,
        "observed": observed,
        "error": error,
        "change": estimate - prior,
    }[field]
    unit = "%" if field in ("forecast", "observed") else "pp"
    comparison = "persistence" if model == "mlp" else "mlp"
    other = prior if model == "mlp" else forecast[i]
    count = int(np.isfinite(error[j]).sum())
    alt_mae = _mae(other[j] - observed[j])
    atm = x.index(0)
    seen = _number(observed[j, atm])
    holdout = scores["by_tenor"][j]
    metrics = [
        {
            "label": "ATM forecast",
            "value": _number(estimate[j, atm]),
            "unit": "%",
            "detail": f"Observed {seen:.2f}% on {target}"
            if seen is not None
            else "No target ATM quote support",
        },
        {
            "label": "Slice MAE",
            "value": _mae(error[j]),
            "unit": "pp",
            "detail": f"{MODELS[comparison]} {alt_mae:.3f} pp"
            if count
            else "No paired cells for this maturity",
        },
        {
            "label": "Slice coverage",
            "value": round(100 * count / len(x), 2),
            "unit": "%",
            "detail": f"{count} of {len(x)} paired points at {days} days",
        },
        {
            "label": "2022 MAE",
            "value": holdout[model]["mae"],
            "unit": "pp",
            "detail": f"{days} days · {MODELS[comparison]} {holdout[comparison]['mae']:.3f} pp",
        },
    ]
    points = []
    rows = []
    for k, m in enumerate(x):
        pred, obs = _number(estimate[j, k]), _number(observed[j, k])
        points.append({"x": f"{m:+d}%" if m else "ATM", "a": pred, "b": obs})
        rows.append(
            {
                "Target": target,
                "Days": int(days),
                "Log moneyness %": m,
                "Origin IV %": _number(prior[j, k]),
                f"{MODELS[model]} IV %": pred,
                "Observed IV %": obs,
                "Error pp": _number(error[j, k]),
            }
        )
    note = "No paired cells at this maturity. Try 30 days. " if not count else ""
    note += f"{date} to {target}. Annualized IV in %, error = forecast minus observed in percentage points. "
    note += "Blank cells lack quote support. Crossed, wide or one-sided quotes and missing sessions are excluded. Historical research only."
    return {
        "metrics": metrics,
        "chart": {
            "title": f"{days}-day smile · {target}",
            "unit": "%",
            "a": MODELS[model],
            "b": "Observed",
            "points": points,
        },
        "rows": rows,
        "note": note,
        "extra": {
            "surface": {
                "x": list(x),
                "y": list(y),
                "z": [[_number(v) for v in row] for row in z],
            },
            "unit": unit,
            "field": FIELDS[field],
            "origin": date,
            "target": target,
            "coverage": np.isfinite(error).tolist(),
            "maturity": int(days),
            "x_label": "100 × ln(strike / forward)",
            "y_label": "Days to maturity",
            "holdout": {
                k: v.copy() if isinstance(v, dict) else v
                for k, v in scores.items()
                if k != "by_tenor"
            },
            "tenor_errors": [
                {
                    "days": t["days"],
                    "count": t["count"],
                    "mlp_mae": t["mlp"]["mae"],
                    "persistence_mae": t["persistence"]["mae"],
                }
                for t in scores["by_tenor"]
            ],
        },
    }
