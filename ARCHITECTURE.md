# Volatility Field architecture

## Decision

Neural volatility surface forecaster. Find real publicly accessible options chain history, strike/expiry, underlying and quotes e.g. a public options dataset via Hugging Face, Kaggle or exchange archives, run IV inversion and build comparable moneyness/time surfaces. Train an actual neural network for next-day changes vs persistence, strictly chronological holdout, coverage masks and errors by tenor. If robust measured chains unavailable use an explicit financial simulator calibrated to real underlying time series with clear labeling, keep measured inputs and simulation separate. Provide date, maturity and model/field controls, return extra.surface={x:[numbers],y:[numbers],z:[[numbers or null]]} where z rows match y. Include a slice and forecast errors. No trading claims.

## Data flow

```mermaid
flowchart LR
  A[Source and manifest] --> B[Validated local snapshot]
  B --> C[EDA and checks]
  B --> D[Baseline and evaluation]
  D --> E[Scenario engine]
  E --> F[FastAPI]
  F --> G[Web application]
  F --> H[CSV and PDF]
```

The analytical package owns source validation, transformations, scoring and scenarios. The API normalizes requests, records the run identity and serves outputs. The web client presents the returned evidence. Every specialist records units, state, limitations and tests in [CONTEXT.md](CONTEXT.md). A clean checkout must reproduce the included demonstration without credentials.
