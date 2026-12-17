"""Build the feature table: one row per delivery day, target y = DA - F and 27 features (premium/features.py).

Inputs:  $PREMIUM_DATA_DIR/pjm, ice, henry_hub (scripts 01 and 02)
Output:  $PREMIUM_OUT_DIR/features.csv       (derived from PJM data: not published)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from premium.config import OUT_DIR, PEAK  # noqa: E402
from premium import data  # noqa: E402
from premium.features import build, FEATURES  # noqa: E402

if __name__ == "__main__":
    days, da, rt = data.read_hub_prices()
    miss = {k: int(np.isnan(v[:, PEAK]).any(1).sum()) for k, v in (("DA", da), ("RT", rt))}
    print(f"Western Hub: {len(days)} days {days[0]:%Y-%m-%d} .. {days[-1]:%Y-%m-%d}; days with a missing peak hour {miss}")
    ice = data.ice_by_delivery_day(data.read_ice())
    d = build(ice, days, da, rt, data.read_henry_hub())
    print(f"{len(d)} delivery days {d.index[0]:%Y-%m-%d} .. {d.index[-1]:%Y-%m-%d}; gap (days) "
          f"{d.gap.value_counts().sort_index().to_dict()}; mean F - DA {-d.y.mean():+.2f} $/MWh, F > DA on {(d.y < 0).mean():.0%}")
    cov = d[FEATURES].notna().mean()
    print("Feature coverage below 100%: " + ", ".join(f"{k} {v:.1%}" for k, v in cov[cov < 1].items()))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    d.to_csv(OUT_DIR / "features.csv")
    print("Saved", OUT_DIR / "features.csv")
