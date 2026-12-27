# Methods and evidence

## Data and provenance

The measured input is version 1 of [Kyle Graupe's SPY Daily EOD Options
Quotes 2020–2022 dataset on Kaggle](https://www.kaggle.com/datasets/kylegraupe/spy-daily-eod-options-quotes-2020-2022).
The dataset page lists the license as CC0. The archive is also available from
the [Kaggle download API](https://api.kaggle.com/v1/datasets/download/kylegraupe/spy-daily-eod-options-quotes-2020-2022?datasetVersionNumber=1).
`engine/source.py` pins its SHA-256 to
`33a7dc2dfe9dd7bd0f52f155e39511b4cf4ed2c1f91e23e9e8f54c1d486a1e5a`.
Re-check the dataset page and its license before redistributing source data.

The source contains 3,589,079 rows from 758 quote dates. The build aligns it
to the 756 scheduled NYSE sessions from 2020-01-02 through 2022-12-30, using
the [NYSE hours and calendar](https://www.nyse.com/markets/hours-calendars).
Nine source dates are outside that calendar; seven scheduled sessions have no
source date. Missing sessions remain missing and are never forward-filled.
The source parser keeps only options 3–125 calendar days from expiry and
strikes between 85% and 116% of the reported spot. Source validation checks
the CSV schema, row and date counts, spot consistency, archive size, and
archive checksum.

## Quotes, implied volatility, and grid

For each quote, the midpoint is `(bid + ask) / 2`. A leg is retained only if
the bid is positive, the ask is finite and at least the bid, and the spread is
no wider than 45% of the midpoint. For each expiry, the build estimates the
forward from put-call parity, `F = median(K + Cmid - Pmid)`, using strikes
within 2% of spot. At least three valid pairs are required, and the inferred
forward must be within 4% of spot. It then uses the put below the forward and
the call at or above it, normalized by the forward.

Each retained out-of-the-money quote is inverted by 32 bisection steps on a
European Black formula with unit discount factor. The standard deviation is
`sigma * sqrt(calendar_days / 365)` and log-moneyness is `ln(K / F)`. The
search range is 1%–300% annualized volatility; prices outside the strict
Black prices at those bounds are excluded, not clipped. The maximum measured
price residual per forward is recorded in `data/evaluation.json`.

The fixed surface has 17 log-forward-moneyness points
`x = 100 * ln(K / F)` from -8 to +8 in one-point steps, and 8 calendar-day
maturities `y = [7, 14, 21, 30, 45, 60, 75, 90]`. First, implied total
variance `sigma² * days` is linearly interpolated across moneyness only inside
quote support and only across gaps of at most 3 points. It is then interpolated
in calendar days, still as total variance and only across gaps of at most
35 days. Volatility is recovered as `100 * sqrt(total_variance / days)`.
Unsupported cells remain null/NaN in the derived grid and API surface.

## Forecast experiment

Forecast origins are adjacent entries on the scheduled NYSE session calendar.
Pairs with no shared observed cells are excluded; pairs never bridge a missing
scheduled session or cross the split. Origins before 2022 train the model;
the untouched 2022 origins are the holdout. Training uses 498 adjacent pairs
and 65,119 observed next-session cell changes. The test covers 242 forecast
origins and 31,363 paired grid cells (95.2935% of the possible origin cells).

The pooled two-hidden-layer MLP predicts next-session changes in volatility
percentage points. Per-cell features use the origin's IV, log-moneyness,
log-tenor, smile relative to ATM, short-minus-long ATM term spread, changes
from one and five scheduled sessions earlier, the underlying log return, the
known scheduled-calendar gap, and indicators for missing lag/return features.
Inputs are standardized using training cells only. The target change is
clipped to [-5, 5] only during fitting to limit training outliers; forecasts
and test errors are not clipped. The MLP uses tanh hidden layers of 16 and 8,
Adam, batch size 512, learning rate 0.002, alpha 0.5, seed 314159, and 36
epochs. Its portable learned weights are stored as NumPy arrays, not pickled
objects.

Persistence is the direct baseline: the forecast surface equals the origin
surface. Both models are scored on the identical finite origin/target cells;
errors are forecast minus observed IV in volatility percentage points.
No hyperparameter or decision tuning uses 2022. The actual held-out MAE is
1.400833 pp for the MLP and 1.142362 pp for persistence; RMSE is 1.952755 pp
and 1.609767 pp, respectively. Persistence has lower MAE at all eight
maturities. These are historical evaluation results, not evidence of
profitable trading or future predictive performance.

## Rebuild and offline artifacts

From this directory, install the locked Python 3.11 environment. Once
dependencies are available, both build commands recreate the checked-in
derived package without network access:

```powershell
uv sync --python 3.11
uv run --locked python -m engine.build --from-grid
uv run --locked python -m engine.build --offline
```

`--from-grid` retrains and rescales the saved experiment using the permitted
derived grid. `--offline` validates the ignored local `data/raw/spy-v1.zip`
against its pinned checksum, reconstructs the surfaces from the source
archive, then retrains and evaluates. For an explicit pinned download, use
`uv run --locked python -m engine.build --refresh`; it has bounded retries,
timeouts, size and digest checks, and retains an already verified local copy
if a refresh fails. Raw input is excluded by `.gitignore`.

The offline serving artifacts are:

| File | Contents |
| --- | --- |
| `data/grid.npz` | Dates, 17-point `x`, 8-point `y`, measured IV grid, and underlying returns |
| `data/model.npz` | Standardization and portable MLP weights |
| `data/backtest.npz` | Holdout origin indices and MLP forecasts |
| `data/evaluation.json` | Source provenance, coverage/EDA, training record, overall and per-tenor holdout metrics |

`python -m engine.build` uses the verified local archive if available and
downloads only when it is missing or invalid. `engine.catalog()` and
`engine.analyze(params)` read the bundled artifacts; they do not train or
access the network.

## Serving contract

`catalog()` returns title, description, source and URL, snapshot span,
methods, and four `select` controls: valid forecast origin date, maturity in
calendar days, `mlp`/`persistence`, and `forecast`/`observed`/`error`/`change`.
`analyze(params)` accepts a subset of those keys, applies catalog defaults,
and raises `ValueError` for unknown or unsupported values. It returns exactly
four numeric-or-null metrics, a forecast-versus-observation smile chart,
flat evidence rows, a plain-text exclusions/units note, and `extra`.
`extra.surface` has integer moneyness `x`, maturity `y`, and `z` rows matching
`y` with nulls where unsupported. `extra.coverage` marks the common
forecast/observation mask; `extra.holdout` and `extra.tenor_errors` expose
the saved comparison. No custom API route is needed.

## Limitations

This is one ETF, one three-year EOD archive, and a coarse fixed grid. The
forward is estimated from sparse, filtered quotes; the inversion uses a
European Black approximation, unit discounting, and no explicit rates,
dividends, or early exercise, even though SPY options are American-style.
Quote sizes and intraday timing are not modeled. Wide, crossed, one-sided,
unsupported, and missing observations are excluded. Interpolated cells do not
constitute observed quotes, and the surface is not constrained to be
arbitrage-free. The model is a deliberately small pooled benchmark, has no
prediction intervals, and loses to persistence in this holdout. The artifacts
and controls are for reproducible historical analysis only, not investment
advice.
