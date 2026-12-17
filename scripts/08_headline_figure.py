"""README headline figure: cumulative net P&L per lot of the ridge rule vs selling every day.

A simpler version of panel (a) of cumulative_pnl.png (06_figures.py), for the top of the README.

Input:  $PREMIUM_OUT_DIR/daily_pnl.csv (05_evaluate.py)
Output: figures/headline_pnl.png
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from premium.config import OUT_DIR, FIGURES_DIR  # noqa: E402

LINES = [  # column, label, color, style, width
    ("ridge", "Sell only on days with a large forecast premium (ridge)", "#3E5568", "-", 2.2),
    ("always_sell", "Sell every day", "#8A7F72", "-.", 1.5),
]

if __name__ == "__main__":
    d = pd.read_csv(OUT_DIR / "daily_pnl.csv", index_col=0, parse_dates=[0])
    plt.rcParams.update({"font.family": "serif", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.axvspan(pd.Timestamp("2026-01-01"), d.index[-1], color="#EDE9E3", lw=0)
    ax.grid(axis="y", color="#E3E3E3", lw=0.6)
    for col, lab, c, ls, lw in LINES:
        cum = d[col].cumsum() / 1e3
        ax.plot(d.index, cum, color=c, ls=ls, lw=lw, label=f"{lab}  (\\${cum.iloc[-1]:,.0f}k)")
    ax.axhline(0, color="black", lw=0.7)
    ax.set_ylabel("Cumulative net P&L (\\$k per lot)")
    ax.set_title("Out-of-sample cumulative profit, after costs of \\$0.65/MWh", loc="left", fontsize=11)
    ax.legend(frameon=False, fontsize=10, loc="upper left")
    ax.text(pd.Timestamp("2026-03-01"), ax.get_ylim()[0] + 0.04 * (ax.get_ylim()[1] - ax.get_ylim()[0]),
            "2026\n(to Oct 30)", va="bottom", fontsize=9, color="#555555")
    FIGURES_DIR.mkdir(exist_ok=True)
    fig.savefig(FIGURES_DIR / "headline_pnl.png", dpi=200, bbox_inches="tight")
    print("Saved", FIGURES_DIR / "headline_pnl.png")
