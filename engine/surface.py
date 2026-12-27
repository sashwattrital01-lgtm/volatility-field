"""Black IV inversion and strictly bracketed interpolation of total variance."""

from collections import Counter

import numpy as np
from scipy.special import ndtr

from .source import sessions

X = np.arange(-8, 9)
Y = np.array([7, 14, 21, 30, 45, 60, 75, 90])


def black_price(log_k, standard_deviation):
    """OTM Black premium per unit of forward, with unit discount factor."""
    d1 = -log_k / standard_deviation + 0.5 * standard_deviation
    side = np.where(log_k < 0, -1, 1)
    return side * (
        ndtr(side * d1) - np.exp(log_k) * ndtr(side * (d1 - standard_deviation))
    )


def implied_vol(log_k, days, premium):
    """Annualized decimal IV. Do not clip invalid prices into the search interval."""
    root_t = np.sqrt(days / 365.0)
    low = np.full_like(root_t, 0.01)
    high = np.full_like(root_t, 3.0)
    possible = (premium > black_price(log_k, low * root_t)) & (
        premium < black_price(log_k, high * root_t)
    )
    for _ in range(32):
        mid = (low + high) / 2
        below = black_price(log_k, mid * root_t) < premium
        low = np.where(below, mid, low)
        high = np.where(below, high, mid)
    return np.where(possible, (low + high) / 2, np.nan)


def midpoint(bid, ask):
    mid = (bid + ask) / 2
    ok = (bid > 0) & (ask >= bid) & np.isfinite(ask) & ((ask - bid) <= 0.45 * mid)
    return np.where(ok, mid, np.nan)


def quotes(spot, rows, counts):
    """Estimate a local forward from two-sided pairs before selecting OTM quotes."""
    order = np.lexsort((rows[:, 1], rows[:, 0]))
    dte, strike, cb, ca, pb, pa = rows[order].T
    duplicate = (np.diff(dte) == 0) & (np.diff(strike) == 0)
    if duplicate.any():
        raise ValueError("Duplicate strike and expiry within a session")
    call, put = midpoint(cb, ca), midpoint(pb, pa)
    near = np.abs(strike - spot) <= 0.02 * spot
    parity = strike + call - put
    forward = np.full_like(strike, np.nan)
    for day in np.unique(dte):
        block = dte == day
        pairs = parity[block & near & np.isfinite(parity)]
        if pairs.size >= 3 and abs((f := np.median(pairs)) / spot - 1) <= 0.04:
            forward[block] = f
        else:
            counts["rejected_expiries"] += 1
    price = np.where(strike < forward, put, call)
    ok = np.isfinite(price) & np.isfinite(forward)
    counts["rows_without_forward"] += int(np.isnan(forward).sum())
    counts["rejected_otm_quotes"] += int((np.isfinite(forward) & ~ok).sum())
    return np.column_stack(
        (dte[ok], np.log(strike[ok] / forward[ok]), price[ok] / forward[ok])
    )


def inside(x, values, targets, max_gap):
    """Return NaN outside domain or across sparse intervals. Exact matches survive."""
    good = np.isfinite(values)
    x, values = x[good], values[good]
    if not x.size:
        return np.full(targets.shape, np.nan)
    lower = (np.searchsorted(x, targets, side="right") - 1).clip(min=0)
    upper = np.searchsorted(x, targets).clip(max=len(x) - 1)
    out = np.interp(targets, x, values, left=np.nan, right=np.nan)
    out[x[upper] - x[lower] > max_gap] = np.nan
    return out


def grid(days, log_k, vol):
    """Annual IV in percentage points, indexed by calendar days then 100 log(K/F)."""
    terms = np.unique(days)
    slices = np.empty((terms.size, len(X)))
    for i, day in enumerate(terms):
        index = days == day
        slices[i] = inside(100 * log_k[index], vol[index] ** 2 * day, X, 3)
    total = np.stack([inside(terms, col, Y, 35) for col in slices.T], axis=1)
    return 100 * np.sqrt(total / Y[:, None])


def surfaces(chains):
    dates = np.array(list(sessions()))
    spots = np.full(len(dates), np.nan)
    cube = np.full((len(dates), len(Y), len(X)), np.nan)
    counts = Counter()
    blocks = []
    for i, stamp in enumerate(dates):
        if stamp in chains:
            spots[i], rows = chains[stamp]
            blocks.append((i, quotes(spots[i], rows, counts)))
    # Vectorize across expiries and sessions. Each root only uses its own quote.
    day, k, premium = np.vstack([rows for _, rows in blocks]).T
    iv = implied_vol(k, day, premium)
    ok = np.isfinite(iv)
    counts["inversions"] = int(ok.sum())
    counts["out_of_bounds"] = int((~ok).sum())
    counts["max_price_residual_per_forward"] = float(
        np.max(
            np.abs(black_price(k[ok], iv[ok] * np.sqrt(day[ok] / 365)) - premium[ok])
        )
    )
    start = 0
    for i, rows in blocks:
        end = start + len(rows)
        cube[i] = grid(rows[:, 0], rows[:, 1], iv[start:end])
        start = end
    return dates, spots, np.round(cube, 5), dict(counts)
