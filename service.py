"""HTTP interface to the local snapshot. All downloads share the analysis path."""

import hashlib
import json
import logging
import math
import re
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, JsonValue

import engine
from reporting import csv_report, pdf_report

app = FastAPI(title="Analysis API", version="1.0")
logger = logging.getLogger(__name__)
DIST = Path(__file__).resolve().parent / "web" / "dist"


class Contract(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)


class Option(Contract):
    label: str
    value: str


class Control(Contract):
    key: str = Field(min_length=1)
    label: str
    unit: str = ""


class Choice(Control):
    type: Literal["select"]
    default: str
    options: list[Option] = Field(min_length=1)


class Slider(Control):
    type: Literal["range"]
    min: int | float
    max: int | float
    step: int | float = Field(gt=0)
    default: int | float


class Calendar(Control):
    type: Literal["date"]
    min: str
    max: str
    default: str


class Catalog(Contract):
    title: str
    description: str
    source: str
    source_url: HttpUrl
    snapshot: str
    methods: list[str]
    controls: list[Annotated[Choice | Slider | Calendar, Field(discriminator="type")]]


Number = int | float | None


class Metric(Contract):
    label: str
    value: Number
    unit: str
    detail: str


class Point(Contract):
    x: str
    a: Number
    b: Number
    lo: Number = None
    hi: Number = None


class Chart(Contract):
    title: str
    unit: str
    a: str
    b: str
    points: list[Point]


class Analysis(Contract):
    metrics: list[Metric] = Field(min_length=4, max_length=4)
    chart: Chart
    rows: list[dict[str, str | int | float | bool | None]]
    note: str
    extra: dict[str, JsonValue]


def normalize(control, raw):
    """Keep equivalent query strings, omitted values and explicit defaults identical."""
    match control:
        case Choice():
            if raw in {o.value for o in control.options}:
                return raw
        case Calendar():
            value = date.fromisoformat(raw)
            if value.isoformat() == raw and date.fromisoformat(
                control.min
            ) <= value <= date.fromisoformat(control.max):
                return raw
        case Slider():
            if not re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", raw):
                raise ValueError
            value = float(raw)
            if math.isfinite(value) and control.min <= value <= control.max:
                steps = (value - control.min) / control.step
                if math.isclose(steps, round(steps), abs_tol=1e-8, rel_tol=0):
                    return int(value) if value.is_integer() else value
    raise ValueError


def read_catalog():
    original = engine.catalog()
    spec = Catalog.model_validate(original)
    controls = {c.key: c for c in spec.controls}
    if len(controls) != len(spec.controls):
        raise ValueError("Duplicate control keys in catalog")
    params = {k: normalize(c, str(c.default)) for k, c in controls.items()}
    return original, controls, params


def run(request: Request):
    catalog, controls, params = read_catalog()
    seen = set()
    for key, raw in request.query_params.multi_items():
        if key not in controls:
            raise HTTPException(422, "Unknown control.")
        if key in seen:
            raise HTTPException(422, f"Provide {key} only once.")
        seen.add(key)
        try:
            params[key] = normalize(controls[key], raw)
        except (ValueError, OverflowError):
            raise HTTPException(
                422, f"Invalid value for {controls[key].label}."
            ) from None

    try:
        result = engine.analyze(params.copy())
    except ValueError as exc:
        raise HTTPException(422, str(exc) or "Invalid control combination.") from exc

    checked = Analysis.model_validate(result)
    if checked.rows:
        keys = checked.rows[0].keys()
        if not keys or any(row.keys() != keys for row in checked.rows):
            raise ValueError("Inconsistent evidence columns")
    identity = json.dumps(
        [catalog, params, result],
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()
    run_id = hashlib.sha256(identity).hexdigest()[:16]
    return catalog, {**result, "params": params, "run_id": run_id}


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse({"detail": "Invalid request parameters."}, status_code=422)


@app.exception_handler(Exception)
async def internal_error(request, exc):
    logger.exception("Request failed at %s", request.url.path)
    return JSONResponse({"detail": "Unable to prepare this result."}, status_code=500)


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/api/v1/catalog")
def get_catalog():
    catalog, _, _ = read_catalog()
    return JSONResponse(catalog)


@app.get("/api/v1/analyze")
def analyze(request: Request):
    _, result = run(request)
    return JSONResponse(result, headers={"X-Run-Id": result["run_id"]})


def download(request, extension):
    catalog, result = run(request)
    slug = (
        re.sub(r"[^a-z0-9]+", "-", catalog["title"].lower())[:64].strip("-")
        or "analysis"
    )
    run_id = result["run_id"]
    filename = f"{slug}-{run_id}.{extension}"
    if extension == "csv":
        data, media_type = csv_report(result), "text/csv"
    else:
        data, media_type = pdf_report(catalog, result), "application/pdf"
    return Response(
        data,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Run-Id": run_id,
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.get("/api/v1/report.csv")
def export_csv(request: Request):
    return download(request, "csv")


@app.get("/api/v1/report.pdf")
def export_pdf(request: Request):
    return download(request, "pdf")


if hasattr(engine, "custom_routes"):
    engine.custom_routes(app)

if (DIST / "index.html").is_file():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
