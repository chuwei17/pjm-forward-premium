"""Download the two public EIA inputs.

  ICE next-day trades (EIA wholesale market data, republished from ICE with permission):
      https://www.eia.gov/electricity/wholesale/  ->  ice_electric-<year>final.xlsx (finished years),
      ice_electric-<year>.xlsx (current year)
  Henry Hub daily spot price (series RNGWHHD):
      https://www.eia.gov/dnav/ng/hist/rngwhhdd.htm  ->  RNGWHHDd.xls
If a link has moved, download the files by hand from those pages into the folders below.

Output: $PREMIUM_DATA_DIR/ice/ice_electric-*.xlsx, $PREMIUM_DATA_DIR/henry_hub/RNGWHHDd.xls
Usage:  python scripts/02_download_eia.py
"""
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from premium.config import DATA_DIR, FIRST_DAY, LAST_DAY  # noqa: E402

ICE_FINAL = "https://www.eia.gov/electricity/wholesale/xls/archive/ice_electric-{y}final.xlsx"
ICE_CURRENT = "https://www.eia.gov/electricity/wholesale/xls/ice_electric-{y}.xlsx"
HENRY_HUB = "https://www.eia.gov/dnav/ng/hist_xls/RNGWHHDd.xls"
HEADERS = {"User-Agent": "Mozilla/5.0 (research script)"}


def fetch(url, path):
    if path.exists():
        print(f"already there: {path.name}"); return True
    r = requests.get(url, headers=HEADERS, timeout=120)
    if r.status_code != 200 or len(r.content) < 1000:
        print(f"FAILED ({r.status_code}): {url}"); return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    print(f"saved {path} ({len(r.content) / 1e3:.0f} kB)")
    return True


if __name__ == "__main__":
    ok = True
    for y in range(int(FIRST_DAY[:4]), int(LAST_DAY[:4]) + 1):
        if not fetch(ICE_FINAL.format(y=y), DATA_DIR / "ice" / f"ice_electric-{y}final.xlsx"):
            ok &= fetch(ICE_CURRENT.format(y=y), DATA_DIR / "ice" / f"ice_electric-{y}.xlsx")
    ok &= fetch(HENRY_HUB, DATA_DIR / "henry_hub" / "RNGWHHDd.xls")
    sys.exit(0 if ok else 1)
