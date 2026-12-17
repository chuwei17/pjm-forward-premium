"""P&L and risk statistics. Every number is per lot (800 MWh) and net of the cost c per MWh traded."""
import numpy as np
import pandas as pd

from .config import LOT, DAYS_PER_YEAR, N_BOOT


def daily_pnl(position, y, c):
    """position: +1 sell (earns F - DA = -y), -1 buy (earns y), 0 none. Cost c on every MWh traded."""
    return LOT * (position * (-y) - np.abs(position) * c)


def sharpe(pnl):
    """Annualized Sharpe ratio of delivery-day P&L (days without a trade count as 0), sqrt(250)."""
    pnl = np.asarray(pnl, float)
    return pnl.mean() / pnl.std() * np.sqrt(DAYS_PER_YEAR) if pnl.std() > 0 else np.nan


def drawdown(pnl):
    """Drawdown path in $: fall of cumulative P&L from its previous peak (profits not reinvested)."""
    cum = np.cumsum(pnl)
    return np.maximum.accumulate(np.maximum(cum, 0)) - cum


def var_cvar(pnl, q=0.05):
    pnl = np.asarray(pnl, float)
    v = np.quantile(pnl, q)
    return v, pnl[pnl <= v].mean()


def weekly_groups(index):
    """Positions of the days of each ISO week (blocks for the bootstrap)."""
    iso = index.isocalendar()
    return pd.Series(np.arange(len(index)), index=index).groupby([iso.year.values, iso.week.values]).apply(list).tolist()


def block_ci_sum(v, index, seed=0):
    """95% interval of the total of v, resampling whole ISO weeks (keeps within-week dependence)."""
    groups = weekly_groups(index)
    rng = np.random.default_rng(seed)
    tot = [sum(v[groups[i]].sum() for i in rng.integers(0, len(groups), len(groups))) for _ in range(N_BOOT)]
    return np.percentile(tot, [2.5, 97.5])


def block_ci_mean(v, index, seed=0):
    groups = weekly_groups(index)
    rng = np.random.default_rng(seed)
    m = [np.concatenate([v[groups[i]] for i in rng.integers(0, len(groups), len(groups))]).mean() for _ in range(N_BOOT)]
    return np.percentile(m, [2.5, 97.5])
