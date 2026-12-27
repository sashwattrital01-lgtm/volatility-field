"""Independent read-only audit of engine results, API behavior and exports.

Run from a completed product root with uv run --locked python verify_analysis.py.
No source data or credentials leave the machine. No model code lives here.
"""

import csv
import io
import json
import math
import sys
from datetime import date
from pathlib import Path
from time import perf_counter

import engine

here = Path(__file__).resolve().parent

catalog = engine.catalog()
assert all(
    catalog[k]
    for k in [
        "title",
        "description",
        "source",
        "source_url",
        "snapshot",
        "methods",
        "controls",
    ]
), catalog.keys()
assert isinstance(catalog["methods"], list)
assert catalog["source_url"].startswith("http")
controls = catalog["controls"]
defaults = {item["key"]: item["default"] for item in controls}
assert len(defaults) == len(controls)
candidates = []
for c in controls:
    key = c["key"]
    match c["type"]:
        case "select":
            opts = [o["value"] for o in c["options"]]
            assert c["default"] in opts, c
            assert all(isinstance(o, str) for o in opts), c
        case "range" | "date":
            assert c["min"] <= c["default"] <= c["max"], c
            opts = [c["min"], c["max"]]
            if c["type"] == "date":
                for d in [*opts, c["default"]]:
                    date.fromisoformat(d)
            else:
                assert c["step"] > 0
        case _:
            raise AssertionError(c)
    tests = list(dict.fromkeys(x for x in opts if x != c["default"]))
    if tests:
        candidates.append((key, tests[0]))
        if len(tests) > 1 and "--quick" not in sys.argv:
            candidates.append((key, tests[-1]))
    else:
        print("fixed", key)
print(here.name, str(defaults).encode("ascii", "backslashreplace").decode(), flush=True)


def validate(x):
    json.dumps(x, allow_nan=False)
    assert len(x["metrics"]) == 4
    for m in x["metrics"]:
        assert isinstance(m["label"], str)
        assert m["value"] is None or type(m["value"]) in (float, int), m
        assert isinstance(m["detail"], str) and isinstance(m["unit"], str)
    ch = x["chart"]
    assert all(isinstance(ch[k], str) for k in ["a", "b", "unit", "title"])
    assert isinstance(ch["points"], list) and isinstance(x["rows"], list)
    for p in ch["points"]:
        assert isinstance(p["x"], str), p
        for k in ["a", "b"]:
            assert p[k] is None or (
                isinstance(p[k], (int, float)) and math.isfinite(p[k])
            ), p
    for row in x["rows"]:
        assert set(row) == set(x["rows"][0])
        assert all(
            v is None or type(v) in (str, bool, float, int) for v in row.values()
        )
    assert isinstance(x["extra"], dict) and isinstance(x["note"], str)


def enc(x):
    return json.dumps(x, ensure_ascii=True, allow_nan=False, sort_keys=True)


t0 = perf_counter()
first = engine.analyze(defaults.copy())
validate(first)
assert first["chart"]["points"] and first["rows"], "empty default"
assert enc(first) == enc(engine.analyze({})), "unstable default"
print(
    "default",
    len(first["chart"]["points"]),
    "points",
    len(first["rows"]),
    "rows",
    str([m["value"] for m in first["metrics"]]),
    flush=True,
)
if "--core" not in sys.argv:
    from fastapi.testclient import TestClient

    from service import app

    client = TestClient(app)
    assert client.get("/healthz").status_code == 200
    assert client.get("/api/v1/catalog").json() == catalog

    def check_api(params, z, download=False):
        response = client.get("/api/v1/analyze", params=params)
        assert response.status_code == 200, response.text[:400]
        payload = response.json()
        assert all(payload[k] == v for k, v in z.items()), "disagrees with engine"
        assert payload["run_id"] == response.headers["x-run-id"]
        if download:
            for ext in ("csv", "pdf"):
                file = client.get(f"/api/v1/report.{ext}", params=params)
                assert (
                    file.status_code == 200
                    and file.headers["x-run-id"] == payload["run_id"]
                )
                if ext == "csv":
                    exported = list(
                        csv.DictReader(io.StringIO(file.content.decode("utf-8-sig")))
                    )
                    assert len(exported) == len(z["rows"]), (
                        len(exported),
                        len(z["rows"]),
                    )
                    if exported:
                        assert set(exported[0]) == set(z["rows"][0])
                else:
                    assert (
                        file.content.startswith(b"%PDF")
                        and b"%%EOF" in file.content[-24:]
                    )
        return payload["run_id"]

    base = check_api({}, first, True)
    assert client.get("/api/v1/analyze", params={"wrong_key": 1}).status_code in [
        400,
        422,
    ]

changed = set()
for key, value in candidates:
    params = {**defaults, key: value}
    try:
        another = engine.analyze(params.copy())
    except ValueError as exc:
        print("guarded", key, ascii(value), ascii(str(exc))[:160])
        if "--core" not in sys.argv:
            assert client.get("/api/v1/analyze", params=params).status_code in [
                400,
                422,
            ]
        continue
    validate(another)
    if "--core" not in sys.argv:
        assert base != check_api(params, another, not changed and bool(another["rows"]))
    if any(another[k] != first[k] for k in ("metrics", "chart", "rows", "extra")):
        changed.add(key)
    print("tested", key, ascii(value), len(another["rows"]), "rows", flush=True)
print("unchanged", sorted(set(defaults) - changed))
assert changed
print("PASS", here.name, round(perf_counter() - t0, 2), "sec", flush=True)
