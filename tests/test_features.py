"""The features of delivery day D must not change when prices after the trade day T are changed."""
import numpy as np
import pandas as pd

from premium.features import build, FEATURES


def toy_inputs(n=80, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.date_range("2024-01-01", periods=n)
    da = 40 + rng.normal(0, 5, (n, 24)); rt = da + rng.normal(0, 8, (n, 24))
    ds = days[days.dayofweek < 5][5:]
    trade = [d - pd.Timedelta(days=3 if d.dayofweek == 0 else 1) for d in ds]
    ice = pd.DataFrame({"trade": trade, "F": 41 + rng.normal(0, 3, len(ds)), "high": 45.0, "low": 38.0,
                        "volume": 4000.0, "trades": 5.0, "counterparties": 4.0}, index=ds)
    hh = pd.Series(3 + rng.normal(0, 0.1, n), index=days)
    return ice, days, da, rt, hh


def test_no_look_ahead():
    ice, days, da, rt, hh = toy_inputs()
    base = build(ice, days, da, rt, hh)
    D = base.index[30]; T = base.loc[D, "trade"]
    da2, rt2 = da.copy(), rt.copy()
    after = days > T
    da2[after] += 1000; rt2[after] += 1000                    # change every price after the trade day
    hh2 = hh.copy(); hh2[hh2.index >= T] += 50
    new = build(ice, days, da2, rt2, hh2)
    # RT of hours 0-9 on T is known by 11:00 on T; nothing later may enter
    assert np.allclose(base.loc[D, FEATURES].astype(float), new.loc[D, FEATURES].astype(float), equal_nan=True)
    assert not np.isclose(base.loc[D, "y"], new.loc[D, "y"])  # the target does change: it is in the future
