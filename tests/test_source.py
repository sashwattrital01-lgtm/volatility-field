import hashlib
from collections import Counter
from contextlib import contextmanager

import httpx
import numpy as np
import pytest

from engine import source
from engine.surface import black_price, grid, implied_vol, inside, midpoint, quotes


def test_calendar_skips_non_sessions():
    dates = list(source.sessions())
    assert len(dates) == 756
    assert dates[dates.index("2022-06-17") + 1] == "2022-06-21"
    assert "2022-11-24" not in dates
    assert "2021-11-26" in dates


def test_fetch_validates_then_atomically_recovers(tmp_path, monkeypatch):
    path = tmp_path / "local.zip"
    path.write_bytes(b"truncated")
    with pytest.raises(ValueError, match="verified"):
        source.fetch(path, offline=True)
    expected = b"verified test response"
    monkeypatch.setattr(source, "DIGEST", hashlib.sha256(expected).hexdigest())
    monkeypatch.setattr(source.time, "sleep", lambda _: None)
    requests = []

    @contextmanager
    def stream(method, url, **kwargs):
        requests.append(kwargs)
        assert method == "GET" and url == source.URL and kwargs["timeout"].read > 0
        if len(requests) == 1:
            raise httpx.ReadTimeout("interrupted")
        body = expected if len(requests) == 3 else b"corrupt"
        yield httpx.Response(200, content=body, request=httpx.Request(method, url))

    monkeypatch.setattr(source.httpx, "stream", stream)
    assert source.fetch(path).read_bytes() == expected
    assert len(requests) == 3
    assert source.fetch(path, offline=True) == path
    assert source.fetch(path, refresh=True).read_bytes() == expected
    assert len(requests) == 6
    assert not path.with_suffix(".part").exists()


def test_otm_black_round_trip_and_bad_price_bounds():
    day = np.array([7.0, 30.0, 90.0])
    k = np.array([-0.04, 0, 0.04])
    vol = np.array([0.49, 0.23, 0.16])
    p = black_price(k, vol * np.sqrt(day / 365))
    np.testing.assert_allclose(implied_vol(k, day, p), vol, atol=1e-8)
    assert np.isnan(implied_vol(k, day, np.array([-1.0, 0.0, 2.0]))).all()


def test_parity_forward_and_otm_leg():
    # All pairs imply a 101 forward at unit discount.
    rows = np.array(
        [[30.0, 99, 3, 3, 1, 1], [30.0, 100, 2, 2, 1, 1], [30.0, 102, 1, 1, 2, 2]]
    )
    matched = quotes(100, rows, Counter())
    np.testing.assert_allclose(matched[:, 1], np.log(rows[:, 1] / 101))
    np.testing.assert_allclose(matched[:, 2], np.ones(3) / 101)
    assert quotes(100, rows[:2], Counter()).shape == (0, 3)
    with pytest.raises(ValueError, match="Duplicate"):
        quotes(100, np.vstack([rows, rows[0]]), Counter())


def test_quote_quality_and_interpolation_support():
    result = midpoint(
        np.array([0.0, 1.0, 2.0, 3.0, 4.0]), np.array([1.0, 2.0, 1.0, np.nan, 4.2])
    )
    assert np.isnan(result[:4]).all()
    assert result[-1] == pytest.approx(4.1)
    x = np.array([0.0, 2.0, 10.0])
    output = inside(x, x**2, np.array([-1.0, 1.0, 5.0, 10.0, 11.0]), 3)
    np.testing.assert_allclose(output, [np.nan, 2.0, np.nan, 100.0, np.nan])


def test_term_interpolation_is_in_total_variance():
    points = grid(np.array([7.0, 21.0]), np.zeros(2), np.array([0.2, 0.4]))
    expected = 100 * np.sqrt((7 * 0.2**2 + 21 * 0.4**2) / 2 / 14)
    assert points[1, 8] == pytest.approx(expected)
    assert np.isnan(points[3:]).all()
    assert np.isnan(points[:, 0]).all()
