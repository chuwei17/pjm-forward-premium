import numpy as np
import pandas as pd

from premium.metrics import daily_pnl, sharpe, drawdown, var_cvar


def test_pnl_signs_and_cost():
    y = np.array([-2.0, 3.0, -1.0])                 # y = DA - F; selling earns F - DA = -y
    pos = np.array([1.0, 1.0, 0.0])
    pnl = daily_pnl(pos, y, c=0.5)
    assert np.allclose(pnl, 800 * np.array([2.0 - 0.5, -3.0 - 0.5, 0.0]))
    assert np.allclose(daily_pnl(-pos, y, 0.0), -daily_pnl(pos, y, 0.0))     # buying is the mirror image


def test_sharpe_counts_idle_days_and_uses_sqrt_250():
    v = np.array([1.0, -1.0, 2.0, 0.0])
    assert np.isclose(sharpe(v), v.mean() / v.std() * np.sqrt(250))


def test_drawdown_starts_from_zero_capital():
    dd = drawdown(np.array([-5.0, 10.0, -3.0, -4.0, 8.0]))   # cumulative -5, 5, 2, -2, 6
    assert np.allclose(dd, [5, 0, 3, 7, 0])


def test_var_cvar():
    v, cv = var_cvar(np.arange(100.0), q=0.05)
    assert v <= cv + 5 and cv <= v
