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

### Analytics implementation - 2026-12-27

Implemented on `feat/analytics` from commit `8434148`.

- `engine/source.py`: fetches/checks the pinned Kaggle v1 archive, validates the CSV schema and records, and applies the 2020–2022 NYSE session calendar. Verified archive SHA-256: `33a7dc2dfe9dd7bd0f52f155e39511b4cf4ed2c1f91e23e9e8f54c1d486a1e5a`.
- `engine/surface.py`: filters and pairs midpoint quotes, estimates per-expiry forwards, inverts OTM quotes and interpolates total variance onto `x` = 17 `100 * ln(K/F)` points (-8 through +8), `y` = 8 calendar maturities (7, 14, 21, 30, 45, 60, 75, 90 days). Unsupported cells remain missing. The inclusive 2% forward-pair boundary uses price-unit comparisons to avoid floating-point rejection.
- `engine/model.py`: fixed chronological 2020–21 fit / 2022 holdout, point-in-time features and seeded 16x8 tanh MLP. Scores MLP and persistence on the same origin/target cell mask.
- `engine/build.py`: repeatable `--from-grid`, `--offline`, default cached/download, and `--refresh` workflows. Generates `data/grid.npz`, `data/model.npz`, `data/backtest.npz`, and `data/evaluation.json`. Large raw source remains ignored under `data/raw/`.
- `engine/__init__.py`: exports `catalog()` and `analyze(params)`. Catalog controls are `date`, `maturity`, `model`, and `field`, all selects restricted to valid precomputed values. `analyze` merges defaults and rejects unknown/invalid inputs with `ValueError`. It returns `{metrics, chart, rows, note, extra}`; metrics has four `{label,value,unit,detail}` records, chart compares forecast with observed IV, rows are flat evidence, and `extra.surface={x,y,z}` has one `z` row per `y` plus unit, field, origin, target, paired-cell coverage, holdout summary and per-tenor errors. No custom routes, service, or UI are part of this specialist implementation.
- `tests/test_source.py`, `tests/test_model.py`, `tests/test_engine.py`: cover pinned-source recovery and schema-derived counts, option math and interpolation support, strict time split/training-only scaling, future-mutation leakage checks, exported-weight reproducibility, common-mask scoring, interface shape/JSON finiteness, control behavior and invalid parameters.
- `docs/methods.md`: data-source citation and license caveat, math, model/split, output contract, rebuild commands, artifacts, measured results, and limitations.

Rebuilt from the verified local archive with `uv run --locked python -m engine.build --offline`; also retrained from the bundled grid with `--from-grid`. Both reproduced the saved evidence. The archive has 3,589,079 rows, 758 dates (9 off-calendar, 7 absent scheduled sessions), 1,176,050 valid IV inversions, 98,313 covered grid cells out of 102,816, and maximum Black price residual `8.03795641157734e-11` per forward. The model trains on 65,119 changes from 498 pairs and evaluates on 242 2022 origins: 31,363 paired cells (95.2935% coverage). Holdout MAE is 1.400833 volatility points for MLP versus 1.142362 for persistence; RMSE is 1.952755 versus 1.609767. Persistence has lower MAE at every tenor.

Verified with Python 3.11 (`uv sync --python 3.11`), `uv run --locked python verify_analysis.py --core` (PASS; default output has 17 chart points and 17 evidence rows; date, maturity, model and field controls each change results), `uv run --locked pytest -q` (14 passed), `uv run --locked ruff check .` (PASS), and `uv run --locked ruff format --check .` (11 files already formatted).

Known limitations: single ETF and 3-year EOD dataset; sparse parity-based forwards; European Black approximation with unit discounting and no explicit rates, dividends or early exercise; quote sizes/intraday timing omitted; missing/sparse quotes leave masked cells; interpolation is not arbitrage constrained; no prediction intervals; MLP underperforms persistence. Historical analysis only, not trading advice.

## Service integration

Verified 43ee97d with the FastAPI service on 27 December 2026. The 27 Python tests passed, including evidence checks against the installed engine. The service normalizes query inputs and tags each response with an identifier derived from the inputs and the result. CSV and PDF export routes share the same identifier. Run uv run --locked python -m pytest -q to verify the integration.

## Web release

The React and TypeScript application lives in `web/src`. `Experience.tsx` implements the volatility surface view. The dashboard reuses the service parameters in the URL and both downloads. The default response, alternative settings, phone widths, retry behavior and evidence table are exercised in `web/tests`. The release check passed 27 Python tests and 5 browser tests, including all 4 catalog controls. The original brief above records design intent. See [methods](docs/methods.md) for the implemented assumptions.
