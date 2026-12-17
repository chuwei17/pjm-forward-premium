"""One row per delivery day D: the target and 27 features, all known before 11:00 EPT on the trade day T.

T is the ICE trade date (D-1, the Friday before a Monday, earlier around holidays); 11:00 EPT on T is PJM's
day-ahead bid deadline, when the DEC must be submitted.

Target (per MWh, Western Hub peak HE08-23):  y = DA - F.  Selling 1 lot on ICE + DEC in PJM earns -y = F - DA.

Features
  ICE (8)        F, high - low, F - low, high - F, log trades, log counterparties, log volume, F - previous F
                 (EIA's daily summary covers trades 07:00-12:00 EPT, one hour past the PJM deadline)
  PJM prices (6) DA peak of T (cleared on T-1), F - DA(T), RT peak of T-1, RT mean of hours 0-9 of T,
                 std of the daily RT peak over T-20..T-1, mean DA - RT peak over T-7..T-1
  premia (3)     mean F - DA over the last 5 / 20 delivery days D' <= T (their DA is known);
                 mean F - RT over the last 20 with D' <= T-1
  gas (2)        Henry Hub spot of the last trade date <= T-1 and its log change vs <= T-6
  calendar (8)   weekday of D (one-hot Mon-Fri), month sin / cos, gap = D - T in days
"""
import numpy as np
import pandas as pd

from .config import PEAK

FEATURES = ["F", "ice_range", "F_minus_low", "high_minus_F", "log_trades", "log_cp", "log_volume", "F_change",
            "DA_T", "F_minus_DA_T", "RT_Tm1", "RT_T_early", "rt_vol20", "dart_7d",
            "prem5", "prem20", "fr20",
            "hh", "hh_chg5",
            "gap", "month_sin", "month_cos", "dow_Mon", "dow_Tue", "dow_Wed", "dow_Thu", "dow_Fri"]


def build(ice, days, da, rt, hh):
    """ice: one row per delivery day (data.ice_by_delivery_day); days, da, rt: Western Hub (days x 24);
    hh: Henry Hub daily series. Returns a DataFrame indexed by delivery day."""
    one_day = pd.Timedelta(days=1)
    da_pk = pd.Series(da[:, PEAK].mean(1), index=days)
    rt_pk = pd.Series(rt[:, PEAK].mean(1), index=days)
    rt_early = pd.Series(rt[:, 0:10].mean(1), index=days)                 # hours 0-9: known by 11:00 on T
    d = ice.join(pd.DataFrame({"DA": da_pk, "RT": rt_pk}), how="inner").dropna(subset=["F", "DA", "RT"]).copy()
    T, D = pd.DatetimeIndex(d["trade"]), d.index
    d["gap"] = (D - T).days

    # targets and the two legs (for reference)
    d["y"] = d.DA - d.F
    d["F_RT"], d["RT_DA"] = d.F - d.RT, d.RT - d.DA

    # ICE row of the trade day
    d["ice_range"] = d.high - d.low
    d["F_minus_low"], d["high_minus_F"] = d.F - d.low, d.high - d.F
    d["log_trades"], d["log_cp"], d["log_volume"] = np.log1p(d.trades), np.log1p(d.counterparties), np.log1p(d.volume)
    d["F_change"] = d.F - d.F.shift(1)                                   # previous delivery day: traded earlier

    # PJM prices known on T
    d["DA_T"] = da_pk.reindex(T).to_numpy()
    d["F_minus_DA_T"] = d.F - d.DA_T
    d["RT_Tm1"] = rt_pk.reindex(T - one_day).to_numpy()
    d["RT_T_early"] = rt_early.reindex(T).to_numpy()
    d["rt_vol20"] = rt_pk.rolling(20, min_periods=10).std().reindex(T - one_day).to_numpy()
    d["dart_7d"] = (da_pk - rt_pk).rolling(7, min_periods=4).mean().reindex(T - one_day).to_numpy()

    # premia of earlier delivery days that are already known
    prem, fr, ds = (d.F - d.DA).to_numpy(), (d.F - d.RT).to_numpy(), D.to_numpy()
    k_da = np.searchsorted(ds, T.to_numpy(), side="right")                # rows with D' <= T
    k_rt = np.searchsorted(ds, (T - one_day).to_numpy(), side="right")    # rows with D' <= T-1
    last = lambda a, k, n: a[max(0, k - n):k].mean() if k >= min(n, 3) else np.nan
    d["prem5"] = [last(prem, k, 5) for k in k_da]
    d["prem20"] = [last(prem, k, 20) for k in k_da]
    d["fr20"] = [last(fr, k, 20) for k in k_rt]

    # natural gas
    asof = lambda w: hh.to_numpy()[np.clip(hh.index.searchsorted(w, side="right") - 1, 0, None)]
    h1, h6 = asof(T - one_day), asof(T - 6 * one_day)
    d["hh"], d["hh_chg5"] = h1, np.log(h1 / h6)

    # calendar
    d["month_sin"], d["month_cos"] = np.sin(2 * np.pi * D.month / 12), np.cos(2 * np.pi * D.month / 12)
    for j, name in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri")):
        d[f"dow_{name}"] = (D.dayofweek == j).astype(int)
    return d[["trade", "DA", "RT", "y", "F_RT", "RT_DA"] + FEATURES]
