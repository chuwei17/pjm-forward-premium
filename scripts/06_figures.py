"""README figure: (a) cumulative net P&L per lot of every rule, (b) drawdown of the main rule vs always selling.

Input:  $PREMIUM_OUT_DIR/daily_pnl.csv (05_evaluate.py)
Output: figures/cumulative_pnl.png
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from premium.config import OUT_DIR, FIGURES_DIR, CAPITAL, COSTS  # noqa: E402
from premium.metrics import drawdown  # noqa: E402

LINES = [  # column, label, color, style, width
    ("ridge", "Ridge, selective", "#3E5568", "-", 2.0),
    (f"ridge_c{COSTS[1]}", f"Ridge, cost ${COSTS[1]}/MWh", "#3E5568", "--", 1.3),
    ("trees", "Boosted trees", "#7A93AC", "-", 1.1),
    ("mlp", "Neural net (MLP)", "#C4935E", "-", 1.1),
    ("logit", "Logistic (direction)", "#8FA98F", "-", 1.1),
    ("always_sell", "Always sell", "#8A7F72", "-.", 1.3),
    ("tail_filter", "Extreme-day filter", "#B08C9A", ":", 1.4),
]

if __name__ == "__main__":
    d = pd.read_csv(OUT_DIR / "daily_pnl.csv", index_col=0, parse_dates=[0])
    plt.rcParams.update({"font.family": "serif", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True, gridspec_kw={"height_ratios": [2.3, 1], "hspace": 0.12})
    for a in (ax, bx):
        a.axvspan(pd.Timestamp("2026-01-01"), d.index[-1], color="#EDE9E3", lw=0)
        a.grid(axis="y", color="#E3E3E3", lw=0.6)
    for col, lab, c, ls, lw in LINES:
        if col in d:
            cum = d[col].cumsum() / 1e3
            ax.plot(d.index, cum, color=c, ls=ls, lw=lw, label=f"{lab}  ({cum.iloc[-1]:+,.0f})")
    ax.axhline(0, color="black", lw=0.7)
    ax.set_ylabel("Cumulative net P&L ($k per lot)")
    ax.set_title("(a) Out-of-sample cumulative profit, cost $0.65/MWh unless stated", loc="left", fontsize=11)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    ax.text(pd.Timestamp("2026-01-10"), ax.get_ylim()[1] * 0.97, "2026\n(to 30 Oct)", va="top", fontsize=9, color="#555555")
    for col, lab, c, ls, lw in (LINES[0], LINES[5]):
        bx.fill_between(d.index, -drawdown(d[col].to_numpy()) / CAPITAL * 100, 0, color=c, alpha=0.35 if col == "ridge" else 0.18,
                        lw=0, label=lab)
    bx.set_ylabel("Drawdown (% of $427k)")
    bx.set_title("(b) Drawdown from the previous peak", loc="left", fontsize=11)
    bx.legend(frameon=False, fontsize=9, loc="lower left")
    fig.text(0.01, -0.01, "Per 800-MWh lot, walk-forward test, delivery days 2 Jan 2020 to 30 Oct 2026; each year fit on all earlier "
             "delivery days. Shaded: 2026, reported separately.", fontsize=8.5, color="#555555")
    FIGURES_DIR.mkdir(exist_ok=True)
    fig.savefig(FIGURES_DIR / "cumulative_pnl.png", dpi=200, bbox_inches="tight")
    print("Saved", FIGURES_DIR / "cumulative_pnl.png")
