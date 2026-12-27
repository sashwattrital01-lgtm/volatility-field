# Volatility Field

## Decision and scope

Neural volatility surface forecaster. Find real publicly accessible options chain history, strike/expiry, underlying and quotes e.g. a public options dataset via Hugging Face, Kaggle or exchange archives, run IV inversion and build comparable moneyness/time surfaces. Train an actual neural network for next-day changes vs persistence, strictly chronological holdout, coverage masks and errors by tenor. If robust measured chains unavailable use an explicit financial simulator calibrated to real underlying time series with clear labeling, keep measured inputs and simulation separate. Provide date, maturity and model/field controls, return extra.surface={x:[numbers],y:[numbers],z:[[numbers or null]]} where z rows match y. Include a slice and forecast errors. No trading claims.

## Engineering contract

The specialist owns the entire functional analytical core. Work exclusively inside this repository on the assigned feature branch. The lead owns all web UI, shared service integration, verification and publishing. Use no other repository for edits. Read this file and ARCHITECTURE.md, check git status, log your handoff here. Exclude credentials, bulk data, private rows, caches and environments. Do not publish or delegate. Run the work and commit only relevant files.

Use Python 3.11 with uv, a root package `engine/` with `__init__.py` exporting `catalog()` and `analyze(params)`, `python -m engine.build` for repeatable data and analysis, `tests/` for pytest. Supply pyproject.toml and uv.lock. Include fastapi, uvicorn, reportlab, httpx, pytest and ruff as dependencies along with what you use. No project installation required. The application must work from its own checkout offline with permitted compact derived results. Cache large raw data in ignored data/raw/. Public ingestion must use timeouts, retry, validation and recovery. Include reproducible scripted EDA, baseline and held-out metrics, trained artifact or deterministic backtest with provenance. Provide docs/methods.md with exact math, data URL, licensing, rebuild instructions and limitations. Test data integrity, timing/leakage, metrics, parameters and deterministic outcomes. No mock, placeholder or hardcoded outputs. Explicit simulations are allowed where specified.

### Interface to the common service

Return plain JSON-safe Python dicts, lists and scalars. Finite numbers only. All listed keys required unless marked optional. Endpoint code is provided separately, so do not edit service.py. If the brief requires extra functionality export `custom_routes(app)` from engine to attach dedicated FastAPI routes. Document and test those endpoints.

- `catalog()` returns `{title, description, source, source_url, snapshot, methods, controls}`. All are strings except methods (list of explanatory strings) and controls (list). Include data time span and source type. Use absolute public source URL.
- Each control is `{key,label,type,default}`. Type `select` adds `options:[{value,label}]` with string values and string default. Type `range` adds numeric `min,max,step` and numeric default, optional string unit. Type `date` adds ISO min,max and default. For date ranges use start and end. Set useful meaningful defaults. Use 3–6 controls. At least one control must change a decision or measured outcome.
- `analyze(params)` receives a dict of normalized values in catalog types, merges any missing defaults itself, and raises ValueError for invalid combinations. Return `{metrics,chart,rows,note,extra}`. Include a useful reason for supported empty results. Provide sensible limits on work and payload. No network or training per request.
- `metrics` is a list of exactly four `{label,value,unit,detail}`. Value is numeric or null for undefined. Unit and detail are strings. Include a meaningful comparison vs baseline or prior period in detail where applicable. Percent values use 0–100 scale.
- `chart` is `{title,unit,a,b,points}`. a and b are short names of TWO directly comparable numeric series in the same units, e.g. measured vs predicted. points is a list of `{x,a,b}` with x being a date, category or label string and a,b finite numbers or null. Optional lo,hi for bands. Aim for 12–500 points. Preserve peaks and correct aggregation. Never invent observations to fill gaps.
- `rows` is a list of flat dicts with consistent human-readable keys, primitives only, e.g. event, score, action and actual outcome. Expose meaningful evidence, not KPI copies. Name exclusions and units in `note`, a short plain text string. `extra` is a dict for project-specific structured data, possibly empty. No HTML.
- Common service will provide GET /healthz, /api/v1/catalog, /api/v1/analyze and /api/v1/report.csv or report.pdf with query controls. It binds evidence, charts, reports and the UI to the same inputs.

### Handoff

Append exact modules and schemas, data dates, refresh commands, actual metrics, test counts, limitations and any extra API contract. Run uv sync --python 3.11, uv run --locked pytest -q, uv run --locked ruff check . and uv run --locked ruff format --check . before returning. Commit and record the commit in .ai/STATE.md. The lead will make the final handoff after integration.

## Module log

The design is approved. The analytical branch owns the next entry.
