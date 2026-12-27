"""Contract tests run against the engine and snapshot in this checkout."""

import csv
import io
import re

import pytest
from fastapi.testclient import TestClient

import engine
from reporting import csv_report
from service import DIST, app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as session:
        yield session


@pytest.fixture(scope="module")
def default_run(client):
    response = client.get("/api/v1/analyze")
    assert response.status_code == 200, response.text
    data = response.json()
    assert re.fullmatch("[0-9a-f]{16}", data["run_id"])
    assert response.headers["X-Run-Id"] == data["run_id"]
    return data


def test_health_and_catalog(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/api/v1/catalog").json() == engine.catalog()
    if (DIST / "index.html").is_file():
        assert client.get("/").content == (DIST / "index.html").read_bytes()


def test_default_analysis_and_query_order(client, default_run):
    defaults = {c["key"]: c["default"] for c in reversed(engine.catalog()["controls"])}
    assert default_run["params"] == defaults
    assert len(default_run["metrics"]) == 4
    assert client.get("/api/v1/analyze", params=defaults).json() == default_run


@pytest.mark.parametrize("route", ["analyze", "report.csv", "report.pdf"])
def test_reject_unknown_and_duplicate_controls(client, route):
    c = engine.catalog()["controls"][0]
    url = "/api/v1/" + route
    for params in ({"_unknown_": "x"}, [(c["key"], c["default"])] * 2):
        response = client.get(url, params=params)
        assert response.status_code == 422
        assert response.json()["detail"]


def test_validate_each_control(client):
    for control in engine.catalog()["controls"]:
        invalid = ["__invalid__"]
        if control["type"] == "range":
            invalid.extend(
                [
                    "nan",
                    "-inf",
                    control["max"] + control["step"],
                    control["min"] + control["step"] / 2,
                ]
            )
        if control["type"] == "date":
            invalid.extend(["2025-02-29", "20200101"])
        for value in invalid:
            response = client.get("/api/v1/analyze", params={control["key"]: value})
            assert response.status_code == 422, control["key"]
            assert response.json()["detail"]


def test_evidence_csv(client, default_run):
    response = client.get("/api/v1/report.csv", params=default_run["params"])
    run_id = default_run["run_id"]
    assert response.headers["X-Run-Id"] == run_id
    assert f'{run_id}.csv"' in response.headers["Content-Disposition"]
    assert response.headers["Content-Type"].startswith("text/csv")
    table = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    if rows := default_run["rows"]:
        assert len(table) == len(rows) + 1
        assert all(len(row) == len(rows[0]) for row in table)
    else:
        assert table[0] == ["No matching evidence"]


def test_excel_formula_text_and_csv_quoting():
    cells = ["=1+1", "+2", "-9", " @name", "\t=4", "\n5", "＝6"]
    row = {v: v for v in cells}
    row.update({"negative": -9, "quoted": 'x,"y"\nz', "empty": None})
    text = csv_report({"rows": [row]}).decode("utf-8-sig")
    header, data = csv.reader(io.StringIO(text))
    escaped = ["'" + v for v in cells]
    assert header[: len(cells)] == escaped
    assert data == [*escaped, "-9", 'x,"y"\nz', ""]


def test_pdf_download(client, default_run):
    report = client.get("/api/v1/report.pdf", params=default_run["params"])
    run_id = default_run["run_id"]
    assert report.headers["X-Run-Id"] == run_id
    assert f'{run_id}.pdf"' in report.headers["Content-Disposition"]
    assert report.headers["Content-Type"] == "application/pdf"
    assert report.content.startswith(b"%PDF-")
    assert report.content.rstrip().endswith(b"%%EOF")


def test_invalid_engine_combinations_are_actionable(client, monkeypatch):
    def reject(params):
        raise ValueError("Invalid combination")

    monkeypatch.setattr(engine, "analyze", reject)
    response = client.get("/api/v1/analyze")
    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid combination"


@pytest.mark.parametrize("error", ["inconsistent", "nonfinite", "incomplete"])
def test_invalid_output_is_never_exported(default_run, error, monkeypatch):
    broken = dict(default_run)
    if error == "inconsistent":
        broken["rows"] = [{"a": 1}, {"b": 2}]
    elif error == "nonfinite":
        broken["extra"] = {"nested": [float("nan")]}
    else:
        broken["metrics"] = broken["metrics"][:-1]
    monkeypatch.setattr(engine, "analyze", lambda params: broken)
    with TestClient(app, raise_server_exceptions=False) as session:
        response = session.get("/api/v1/report.csv")
    assert response.status_code == 500
    assert response.json() == {"detail": "Unable to prepare this result."}
