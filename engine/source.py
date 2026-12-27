"""Pinned, public SPY chain archive. Raw rows never enter the serving layer."""

import hashlib
import time
from collections import defaultdict
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from zipfile import ZipFile

import httpx
import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data"
SLUG = "kylegraupe/spy-daily-eod-options-quotes-2020-2022"
SOURCE = f"https://www.kaggle.com/datasets/{SLUG}"
URL = f"https://api.kaggle.com/v1/datasets/download/{SLUG}?datasetVersionNumber=1"
DIGEST = "33a7dc2dfe9dd7bd0f52f155e39511b4cf4ed2c1f91e23e9e8f54c1d486a1e5a"
ARCHIVE = DATA / "raw" / "spy-v1.zip"
MEMBER = "spy_2020_2022.csv"
# NYSE Group published schedules, including the June 2022 Juneteenth closure.
HOLIDAYS = {
    "2020-01-01",
    "2020-01-20",
    "2020-02-17",
    "2020-04-10",
    "2020-05-25",
    "2020-07-03",
    "2020-09-07",
    "2020-11-26",
    "2020-12-25",
    "2021-01-01",
    "2021-01-18",
    "2021-02-15",
    "2021-04-02",
    "2021-05-31",
    "2021-07-05",
    "2021-09-06",
    "2021-11-25",
    "2021-12-24",
    "2022-01-17",
    "2022-02-21",
    "2022-04-15",
    "2022-05-30",
    "2022-06-20",
    "2022-07-04",
    "2022-09-05",
    "2022-11-24",
    "2022-12-26",
}


def sessions():
    day = date(2020, 1, 1)
    while day.year < 2023:
        if day.weekday() < 5 and day.isoformat() not in HOLIDAYS:
            yield day.isoformat()
        day += timedelta(days=1)


def valid(path):
    if not path.is_file():
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == DIGEST


def fetch(path=ARCHIVE, *, offline=False, refresh=False):
    cached = valid(path)
    if cached and not refresh:
        return path
    if offline:
        raise ValueError(f"Need a verified {path} for offline build.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".part")
    for attempt in range(3):
        try:
            with httpx.stream(
                "GET", URL, timeout=httpx.Timeout(45, connect=15), follow_redirects=True
            ) as response:
                response.raise_for_status()
                with temp.open("wb") as file:
                    for chunk in response.iter_bytes(1024**2):
                        file.write(chunk)
                        if file.tell() > 280_000_000:
                            raise ValueError("Oversize archive")
            if not valid(temp):
                raise ValueError("Unexpected SPY archive checksum")
            temp.replace(path)
            return path
        except (httpx.HTTPError, ValueError) as error:
            if attempt == 2:
                if cached:
                    print("Refresh failed. Using verified v1 cache.")
                    return path
                raise RuntimeError(
                    f"Download Kaggle v1 manually from {SOURCE} into {path}."
                ) from error
            time.sleep(2**attempt)
        finally:
            temp.unlink(missing_ok=True)


@cache
def ordinal(raw):
    return date.fromisoformat(raw.strip().decode()).toordinal()


def read_chains(path):
    """One pass, retaining only local strikes and tenors in the build universe."""
    groups = defaultdict(list)
    spots = {}
    days = set(sessions())
    fields = {
        2: "QUOTE_DATE",
        4: "UNDERLYING_LAST",
        5: "EXPIRE_DATE",
        17: "C_BID",
        18: "C_ASK",
        19: "STRIKE",
        20: "P_BID",
        21: "P_ASK",
    }
    count = 0
    with ZipFile(path) as archive, archive.open(MEMBER) as file:
        names = [
            s.strip().strip("[]") for s in next(file).decode("utf-8-sig").split(",")
        ]
        if len(names) != 33 or any(names[i] != name for i, name in fields.items()):
            raise ValueError("Unexpected source schema")
        # These selected columns are unquoted numeric/date tokens in the pinned CSV.
        for count, raw in enumerate(file, 1):
            row = raw.split(b",", 22)
            stamp = row[2].strip().decode()
            spot = float(row[4])
            if not 0 < spot < 1e5 or spots.setdefault(stamp, spot) != spot:
                raise ValueError(f"Invalid or inconsistent spot on {stamp}")
            dte = ordinal(row[5]) - ordinal(row[2])
            if stamp not in days or not 3 <= dte <= 125:
                continue
            strike = float(row[19])
            if 0.85 <= strike / spot <= 1.16:
                groups[stamp].append(
                    (
                        dte,
                        strike,
                        *[float(row[i].strip() or "nan") for i in (17, 18, 20, 21)],
                    )
                )
    if count != 3_589_079 or len(spots) != 758:
        raise ValueError("SPY v1 date or record count mismatch")
    diagnostics = {
        "rows": count,
        "distinct_dates": len(spots),
        "off_calendar": sorted(set(spots) - days),
        "absent_sessions": sorted(days - set(spots)),
        "local_rows": sum(map(len, groups.values())),
    }
    return {d: (spots[d], np.asarray(groups[d])) for d in sorted(groups)}, diagnostics
