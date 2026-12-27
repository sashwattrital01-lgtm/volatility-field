import json

import numpy as np
import pytest

import engine


def test_catalog_and_analysis_match_serving_contract():
    catalog = engine.catalog()
    assert set(catalog) == {
        "title",
        "description",
        "source",
        "source_url",
        "snapshot",
        "methods",
        "controls",
    }
    assert catalog["source_url"].startswith("https://")
    controls = {control["key"]: control for control in catalog["controls"]}
    assert set(controls) == {"date", "maturity", "model", "field"}
    assert all(control["type"] == "select" for control in controls.values())
    assert all(
        control["default"] in [option["value"] for option in control["options"]]
        for control in controls.values()
    )

    result = engine.analyze({})
    json.dumps(result, allow_nan=False)
    assert set(result) == {"metrics", "chart", "rows", "note", "extra"}
    assert len(result["metrics"]) == 4
    assert all(
        set(metric) == {"label", "value", "unit", "detail"}
        and (metric["value"] is None or np.isfinite(metric["value"]))
        for metric in result["metrics"]
    )
    assert set(result["chart"]) == {"title", "unit", "a", "b", "points"}
    assert result["chart"]["points"]
    assert all(
        isinstance(point["x"], str)
        and all(point[key] is None or np.isfinite(point[key]) for key in ("a", "b"))
        for point in result["chart"]["points"]
    )
    assert result["rows"] and all(
        set(row) == set(result["rows"][0]) for row in result["rows"]
    )
    surface = result["extra"]["surface"]
    assert len(surface["z"]) == len(surface["y"])
    assert all(len(row) == len(surface["x"]) for row in surface["z"])
    assert len(result["extra"]["coverage"]) == len(surface["y"])
    assert all(len(row) == len(surface["x"]) for row in result["extra"]["coverage"])
    assert engine.analyze({}) == engine.analyze({})


def test_controls_change_outputs_and_invalid_values_are_rejected():
    default = engine.analyze({})
    catalog = engine.catalog()
    controls = {control["key"]: control for control in catalog["controls"]}
    variants = {
        "date": next(
            option["value"]
            for option in controls["date"]["options"]
            if option["value"] != controls["date"]["default"]
        ),
        "maturity": next(
            option["value"]
            for option in controls["maturity"]["options"]
            if option["value"] != controls["maturity"]["default"]
        ),
        "model": "persistence",
        "field": "error",
    }
    for key, value in variants.items():
        changed = engine.analyze({key: value})
        assert changed != default
        json.dumps(changed, allow_nan=False)
    assert engine.analyze({"field": "error"})["extra"]["unit"] == "pp"
    assert engine.analyze({"field": "observed"})["extra"]["unit"] == "%"
    with pytest.raises(ValueError, match="Invalid model"):
        engine.analyze({"model": "unsupported"})
    with pytest.raises(ValueError, match="only date"):
        engine.analyze({"unexpected": "value"})
    with pytest.raises(ValueError, match="Expected only"):
        engine.analyze(None)
