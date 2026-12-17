"""Readers for the three public/raw sources. Each returns plain pandas / numpy objects."""
import numpy as np
import pandas as pd

from .config import DATA_DIR, HUB_ID, ICE_HUB, TZ, FIRST_DAY, LAST_DAY


def read_ice(folder=None):
    """EIA's daily ICE summaries for the PJM Western Hub RT peak next-day product.
    One row per (trade date, delivery period): volume-weighted price F, high, low, volume, trades, counterparties."""
    folder = folder or DATA_DIR / "ice"
    frames = []
    for f in sorted(folder.glob("ice_electric-*.xls*")):
        d = pd.read_excel(f).iloc[:, :11]
        d.columns = ["hub", "trade", "ds", "de", "high", "low", "F", "change", "volume", "trades", "counterparties"]
        frames.append(d[d["hub"].astype(str).str.strip() == ICE_HUB])
    if not frames:
        raise SystemExit(f"No EIA ICE files in {folder}; run scripts/02_download_eia.py first.")
    d = pd.concat(frames)
    for c in ("trade", "ds", "de"):                                  # mixed date formats across years
        d[c] = pd.to_datetime(d[c].astype(str).str[:10], format="mixed")
    for c in ("high", "low", "F", "volume", "trades", "counterparties"):
        d[c] = pd.to_numeric(d[c].astype(str).str.replace(",", "").str.strip(), errors="coerce")
    return d


def ice_by_delivery_day(ice):
    """Keep single-day deliveries traded before the delivery day; if several trade dates exist for one
    delivery day, keep the latest one."""
    ice = ice[(ice["de"] == ice["ds"]) & (ice["trade"] < ice["ds"])]
    return ice.sort_values("trade").drop_duplicates("ds", keep="last").set_index("ds").sort_index()


def read_henry_hub(path=None):
    """EIA Henry Hub daily spot price, $/MMBtu (series RNGWHHD)."""
    path = path or DATA_DIR / "henry_hub" / "RNGWHHDd.xls"
    hh = pd.read_excel(path, sheet_name="Data 1", skiprows=2)
    hh.columns = ["date", "hh"]
    return hh.dropna().assign(date=lambda x: pd.to_datetime(x["date"])).set_index("date")["hh"].sort_index()


def hourly_to_days(df, col, days):
    """Hourly rows -> array (days, 24) in Eastern time. Latest version of each hour; the repeated 01:00 hour of
    the fall-back day is averaged; the missing 02:00 hour of the spring-forward day takes the 01:00 price."""
    df = df[pd.to_numeric(df["pnode_id"]) == HUB_ID].copy()
    if "version_nbr" in df:
        df = df.sort_values("version_nbr").drop_duplicates("datetime_beginning_utc", keep="last")
    t = pd.to_datetime(df["datetime_beginning_utc"], format="ISO8601")
    t = (t.dt.tz_localize("UTC") if t.dt.tz is None else t).dt.tz_convert(TZ)
    df["day"], df["hour"] = t.dt.tz_localize(None).dt.normalize(), t.dt.hour
    g = df.pivot_table(index="day", columns="hour", values=col, aggfunc="mean").reindex(index=days, columns=range(24))
    g[2] = g[2].fillna(g[1])
    return g.to_numpy(float)


def read_hub_prices(folder=None):
    """Western Hub hourly DA and RT from scripts/01 -> (days, da (days x 24), rt (days x 24))."""
    folder = folder or DATA_DIR / "pjm"
    days = pd.date_range(FIRST_DAY, LAST_DAY)
    out = {}
    for feed, col in (("da_hrl_lmps", "total_lmp_da"), ("rt_hrl_lmps", "total_lmp_rt")):
        files = sorted(folder.glob(f"{feed}_*.csv"))
        if not files:
            raise SystemExit(f"No {feed}_<year>.csv in {folder}; run scripts/01_download_pjm.py first.")
        out[col] = hourly_to_days(pd.concat([pd.read_csv(f) for f in files], ignore_index=True), col, days)
    return days, out["total_lmp_da"], out["total_lmp_rt"]
