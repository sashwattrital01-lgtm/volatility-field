# Volatility Field

**Next-session implied volatility across SPY strikes**

Inspect option quotes as a surface of log moneyness and maturity. Select a tenor to open its smile, switch between forecasts and observations, and locate regions where the source cannot support an estimate.

[Mobile view](docs/mobile.png) · [Methods and data](docs/methods.md) · [Architecture](ARCHITECTURE.md) · [Service contract](CONTEXT.md)

![Volatility Field dashboard showing volatility surface for the default scenario](docs/desktop.png)

## What the default run shows

Across the full 2022 holdout, persistence has lower MAE than the neural network at every maturity. The dashboard distinguishes full-surface results from the selected tenor and session.

| Measure | Result |
| --- | ---: |
| ATM forecast | 19.8292% |
| Slice MAE | 0.7793 pp |
| Slice coverage | 100% |
| 2022 MAE | 1.3876 pp |

`date=2022-12-29` · `maturity=30` · `model=mlp` · `field=forecast`

These values come from the checked-in scenario. Run `uv run --locked python verify_analysis.py` to compare the engine with the service and both downloads.

## Run locally

Install [uv](https://docs.astral.sh/uv/) and Node.js 24 with npm. From a new checkout run the following commands. The dependency lockfiles and included analytical artifacts support a first run without data credentials or retraining.

```sh
git clone https://github.com/sashwattrital01-lgtm/volatility-field.git
cd volatility-field
uv sync --locked --python 3.11
npm --prefix web ci
npm --prefix web run build
uv run --locked uvicorn service:app --host 127.0.0.1 --port 8000
```

On Windows, `.\run.ps1 -Port 8000 -RebuildWeb` handles installation, build and launch from the repository root. Open [the dashboard](http://127.0.0.1:8000/) or [the API reference](http://127.0.0.1:8000/docs). Use a different port when running several projects.

### Docker

```sh
docker build -t volatility-field .
docker run --rm -p 127.0.0.1:8000:8000 volatility-field
```

## Method and scope

Infer the forward from put and call prices. Invert out-of-the-money quotes and interpolate total variance σ²T only between supported observations. A neural network forecasts the next session against a carry-forward surface. The horizontal coordinate is 100 × ln(strike / forward). Errors are annualized volatility percentage points.

**Data** · [Kyle Graupe, SPY daily end-of-day options quotes, 2020–2022](https://www.kaggle.com/datasets/kylegraupe/spy-daily-eod-options-quotes-2020-2022)

[Methods and provenance](docs/methods.md) describe the inputs, split, model assumptions, validation and limitations. To rebuild the evidence, read the source requirements first and then run `uv run --locked python -m engine.build`. A refresh may require network access and can change the reported results. Keep source licenses and attribution with any derivatives.

## How the pieces connect

```mermaid
flowchart LR
    A["SPY · Options chains"] --> B["Validate and prepare"]
    B --> C["Volatility surface"]
    C --> D["Evaluation and evidence"]
    D --> E["FastAPI"]
    E --> F["React dashboard"]
    E --> G["CSV and PDF"]
    F -->|Scenario inputs| E
```

The client reads controls from `GET /api/v1/catalog`. Each `GET /api/v1/analyze` response includes the selected parameters, metrics, chart, evidence, supporting fields and a run ID. The dashboard URL preserves the scenario. `GET /api/v1/report.csv` and `GET /api/v1/report.pdf` accept the same query and return `X-Run-ID`. Use Evidence for sortable records and Method for provenance. The [web source](web/src) and [engine](engine) are independent of any other portfolio repository.

## Verification

The local release passed **27 Python tests** and **5 browser tests**. Stop the running dashboard before the browser suite so Playwright can start its own service.

```sh
uv run --locked python -m pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python verify_analysis.py
cd web
npm ci
npm run build
npx playwright install chromium
npm test
```

The [workflow](.github/workflows/verify.yml) also builds the production container and checks the dashboard, health endpoint and analysis response. To refresh the desktop and phone screenshots, set `CAPTURE=1` before `npm test`. This repository provides a local demonstration. Add a hosted demo link here after deploying and verifying the service. Keep the demonstration on a trusted network until access controls and resource limits are configured.
