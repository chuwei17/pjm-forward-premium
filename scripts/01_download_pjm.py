"""Download hourly day-ahead and real-time LMPs for PJM Western Hub (pnode 51288) from PJM Data Miner 2.

Needs your own Data Miner 2 API key in the environment variable PJM_API_KEY (never in the code):
    PowerShell:  setx PJM_API_KEY "your-key"   (then open a new terminal)
    bash:        export PJM_API_KEY=your-key
Rate limit: non-members may make at most 6 data connections per minute, so every request waits 11 s.
Data older than ~731 days are archived and cannot be filtered by pnode_id; those years are requested for
type=HUB (all ~12 hubs) and filtered to Western Hub locally.
Terms of use: Data Miner 2 data are for internal use; they and data derived from them may not be
redistributed without a PJM Redistribution License. That is why ./data and ./outputs are git-ignored.

Output: $PREMIUM_DATA_DIR/pjm/{da,rt}_hrl_lmps_<year>.csv
Usage:  python scripts/01_download_pjm.py [first_year last_year]      (default 2019 2026; ~16 requests per year)
"""
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from premium.config import DATA_DIR, HUB_ID, FIRST_DAY, LAST_DAY  # noqa: E402

BASE = "https://api.pjm.com/api/v1/"
FEEDS = {"da_hrl_lmps": "total_lmp_da", "rt_hrl_lmps": "total_lmp_rt"}
PAGE = 50_000
PAUSE = 11


def api_key():
    k = os.environ.get("PJM_API_KEY")
    if not k:
        raise SystemExit("Set the environment variable PJM_API_KEY to your Data Miner 2 key first.")
    return k


def get(feed, params, tries=6):
    for t in range(tries):
        time.sleep(PAUSE)
        try:
            r = requests.get(BASE + feed, params=params, timeout=300, headers={"Ocp-Apim-Subscription-Key": api_key()})
        except requests.exceptions.RequestException as e:
            print(f"  no answer ({type(e).__name__}); retrying in {60 * (t + 1)} s", flush=True)
            time.sleep(60 * (t + 1)); continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503, 504):
            print(f"  HTTP {r.status_code}; retrying in {60 * (t + 1)} s", flush=True)
            time.sleep(60 * (t + 1)); continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
    raise RuntimeError(f"giving up on {feed} {params}")


def download(feed, params):
    rows, start = [], 1
    while True:
        js = get(feed, {**params, "rowCount": PAGE, "startRow": start})
        items = js.get("items", [])
        rows += items
        total = js.get("totalRows", len(rows))
        print(f"  {feed}: {len(rows):,} / {total:,} rows", flush=True)
        if len(items) < PAGE or len(rows) >= total:
            return pd.DataFrame(rows)
        start += PAGE


if __name__ == "__main__":
    y0, y1 = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (int(FIRST_DAY[:4]), int(LAST_DAY[:4]))
    out = DATA_DIR / "pjm"
    out.mkdir(parents=True, exist_ok=True)
    archive_cutoff = pd.Timestamp.today().normalize() - pd.Timedelta(days=729)
    for year in range(y0, y1 + 1):
        for feed, col in FEEDS.items():
            path = out / f"{feed}_{year}.csv"
            if path.exists():
                print(f"{feed} {year}: already downloaded"); continue
            # one month at a time: archived months need type=HUB (no pnode filter), the rest pnode_id
            parts = []
            for m in pd.period_range(f"{year}-01", min(pd.Period(f"{year}-12"), pd.Period(LAST_DAY[:7])), freq="M"):
                span = f"{m.start_time:%m/%d/%Y %H:%M} to {m.end_time:%m/%d/%Y} 23:59"
                key = {"type": "HUB"} if m.end_time < archive_cutoff else {"pnode_id": HUB_ID}
                print(f"{feed} {m}: {key}")
                df = download(feed, {**key, "datetime_beginning_ept": span})
                df.columns = [c.lower() for c in df.columns]
                parts.append(df[pd.to_numeric(df["pnode_id"]) == HUB_ID])
            df = pd.concat(parts, ignore_index=True)
            keep = ["datetime_beginning_utc", "datetime_beginning_ept", "pnode_id", col, "row_is_current", "version_nbr"]
            df[[c for c in keep if c in df.columns]].to_csv(path, index=False)
            print(f"{feed} {year}: {len(df):,} Western Hub rows -> {path}")
