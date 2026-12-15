"""Local tables, UTC timestamps, bounded public API access."""

import csv
from datetime import UTC, datetime
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def table(path, rows, fields=None):
    rows = list(rows)
    if fields is None:
        if not rows:
            raise ValueError("No data to write")
        fields = list(rows[0])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def utc(value):
    t = datetime.fromisoformat(value)
    if t.tzinfo is None:
        raise ValueError("Include Z or a UTC offset")
    return t.astimezone(UTC)


def session():
    s = requests.Session()
    s.mount(
        "https://",
        HTTPAdapter(
            max_retries=Retry(
                total=3,
                backoff_factor=1,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["GET"],
            )
        ),
    )
    return s


def bounds(values):
    w, s, e, n = values
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise ValueError("Expected west south east north in degrees")
    return ",".join(map(str, values))
