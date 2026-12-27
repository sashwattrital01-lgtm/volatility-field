"""Run with python -m engine.build. See docs/methods.md for rebuild options."""

import argparse
import json

import numpy as np

from .model import evaluate, fit
from .source import DATA, DIGEST, SOURCE, URL, fetch, read_chains, sessions
from .surface import X, Y, surfaces


def summarize(dates, cube):
    coverage = np.isfinite(cube)
    summary = {
        "first_session": str(dates[0]),
        "last_session": str(dates[-1]),
        "scheduled_sessions": len(dates),
        "with_grid": int(coverage.any(axis=(1, 2)).sum()),
        "covered_cells": int(coverage.sum()),
        "grid_cells": cube.size,
        "by_tenor": [],
    }
    for j, tenor in enumerate(Y):
        sl = cube[:, j]
        q = np.nanpercentile(sl, [5, 50, 95])
        summary["by_tenor"].append(
            {
                "days": int(tenor),
                "coverage_pct": round(100 * np.isfinite(sl).mean(), 4),
                "iv_pct_p05_p50_p95": np.round(q, 5).tolist(),
            }
        )
    return summary


def save_npz(path, **data):
    temp = path.with_suffix(".part")
    with temp.open("wb") as file:
        np.savez_compressed(file, **data)
    temp.replace(path)


def build(*, from_grid=False, offline=False, refresh=False):
    grid_path = DATA / "grid.npz"
    report_path = DATA / "evaluation.json"
    if from_grid:
        provenance = json.loads(report_path.read_text(encoding="utf-8"))["source"]
        with np.load(grid_path, allow_pickle=False) as grid:
            dates, cube, returns = (grid[k] for k in ("dates", "cube", "returns"))
            if not np.array_equal(X, grid["x"]) or not np.array_equal(Y, grid["y"]):
                raise ValueError("Grid axes differ. Use a full rebuild.")
    else:
        chains, source_stats = read_chains(fetch(offline=offline, refresh=refresh))
        dates, spots, cube, filters = surfaces(chains)
        returns = np.round(np.r_[np.nan, 100 * np.diff(np.log(spots))], 7)
        provenance = {
            "dataset": SOURCE,
            "download": URL,
            "sha256": DIGEST,
            "license_as_listed": "CC0",
            **source_stats,
            **filters,
        }
    if not np.array_equal(dates, list(sessions())) or cube.shape != (
        len(dates),
        len(Y),
        len(X),
    ):
        raise ValueError("Misaligned session or grid axes")
    parameters, test, forecast, training = fit(dates, cube, returns)
    report = {
        "source": provenance,
        "eda": summarize(dates, cube),
        "training": training,
        "holdout": evaluate(cube, test, forecast),
    }
    result = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if not from_grid:
        save_npz(grid_path, dates=dates, cube=cube, returns=returns, x=X, y=Y)
    save_npz(DATA / "model.npz", **parameters)
    save_npz(DATA / "backtest.npz", origins=test, forecast=forecast)
    temp = report_path.with_suffix(".part")
    temp.write_text(result, encoding="utf-8", newline="\n")
    temp.replace(report_path)
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--offline", action="store_true", help="Require verified local ZIP"
    )
    mode.add_argument(
        "--refresh", action="store_true", help="Refresh pinned v1 from Kaggle"
    )
    mode.add_argument(
        "--from-grid", action="store_true", help="Retrain from bundled derived data"
    )
    build(**vars(parser.parse_args()))
