"""README figure and table on the premium itself, 2019-2024 (no model):
  (a) daily F - DA with a 60-day rolling mean, (b) its distribution, (c) robustness of the mean premium:
      leave one year out, drop the 5% largest |F - DA| days, median and 5% trimmed mean.
95% intervals: ISO-week block bootstrap, 3,000 draws (premium/metrics.py).

Input:  $PREMIUM_OUT_DIR/features.csv (03_build_features.py)
Output: figures/premium.png, results/premium_robustness.csv
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from premium.config import OUT_DIR, FIGURES_DIR, RESULTS_DIR, COSTS, N_BOOT  # noqa: E402
from premium.metrics import weekly_groups  # noqa: E402

YEARS = range(2019, 2025)


def ci(s, stat, seed=0):
    v, g = s.to_numpy(), weekly_groups(s.index)
    rng = np.random.default_rng(seed)
    b = [stat(np.concatenate([v[g[i]] for i in rng.integers(0, len(g), len(g))])) for _ in range(N_BOOT)]
    return np.percentile(b, [2.5, 97.5])


if __name__ == "__main__":
    d = pd.read_csv(OUT_DIR / "features.csv", index_col=0, parse_dates=[0]).sort_index()
    s = -d["y"]                                                         # premium F - DA, $/MWh
    s = s[(s.index.year >= YEARS[0]) & (s.index.year <= YEARS[-1])]

    # ---- robustness table ----
    rows = []
    def add(label, x, f):
        lo, hi = ci(x, f)
        rows.append({"check": label, "days": len(x), "value": f(x.to_numpy()), "ci95_low": lo, "ci95_high": hi})
    add(f"All years {YEARS[0]}–{str(YEARS[-1])[2:]}", s, np.mean)
    for y in YEARS:
        add(f"Without {y}", s[s.index.year != y], np.mean)
    a = s.abs()
    add("Without top 5% days", s[a <= a.quantile(0.95)], np.mean)
    add("Median", s, np.median)
    add("5% trimmed mean", s, lambda x: stats.trim_mean(x, 0.05))
    rob = pd.DataFrame(rows)
    RESULTS_DIR.mkdir(exist_ok=True)
    rob.round(4).to_csv(RESULTS_DIR / "premium_robustness.csv", index=False)
    print(rob.round(3).to_string(index=False))

    # ---- figure ----
    BLUE, DARK, GREY, RED = "#7A93AC", "#3E5568", "#B9B4AB", "#A0524D"
    plt.rcParams.update({"font.family": "serif", "font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(13, 6.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.3, 1], hspace=0.42, wspace=0.62)
    ax, hx, rx = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[:, 1])

    clip = s.clip(-20, 20)
    ax.scatter(s.index, clip, s=4, color=GREY, alpha=0.6, lw=0, label="daily F − DA (clipped at ±20)")
    ax.plot(s.rolling(60, min_periods=30).mean(), color=BLUE, lw=1.4, label="60-day rolling mean")
    ax.axhline(0, color="black", lw=0.7)
    ax.set_ylim(-21, 21); ax.set_ylabel("$/MWh")
    ax.set_title(f"(a) Daily premium F − DA, {YEARS[0]}–{YEARS[-1]}", loc="left", fontsize=10.5)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")

    bins = np.arange(-20, 21, 1)
    n, edges, patches = hx.hist(clip, bins=bins, color=GREY, edgecolor="white", lw=0.4)
    for p_, left in zip(patches, edges[:-1]):
        if left >= 0:
            p_.set_facecolor(BLUE)
    hx.axvline(s.mean(), color=DARK, lw=1.2, label=f"mean {s.mean():+.2f}")
    hx.axvline(s.median(), color=DARK, lw=1.0, ls="--", label=f"median {s.median():+.2f}")
    hx.set_xlabel("F − DA, $/MWh (clipped at ±20)"); hx.set_ylabel("Days")
    hx.set_title(f"(b) Right-skewed: F > DA on {(s > 0).mean():.0%} of days (skew {stats.skew(s):+.2f})",
                 loc="left", fontsize=10.5)
    hx.legend(frameon=False, fontsize=8.5, loc="upper right")

    r = rob.iloc[::-1].reset_index(drop=True)
    yy = np.arange(len(r))
    rx.barh(yy, r.ci95_high - r.ci95_low, left=r.ci95_low, color=BLUE, height=0.55)
    rx.plot(r.value, yy, "|", color=DARK, ms=12, mew=1.6)
    rx.set_yticks(yy, [f"{c}  {v:+.2f}" for c, v in zip(r.check, r.value)])
    for c in COSTS:
        rx.axvline(c, color=RED, lw=1)
        rx.text(c, len(r) - 0.35, f"cost {c}", color=RED, ha="center", fontsize=8.5)
    rx.set_xlim(0, 1.5); rx.set_xlabel("$/MWh")
    rx.set_title("(c) Mean premium: estimate and 95% interval", loc="left", fontsize=10.5)
    rx.tick_params(axis="y", length=0, labelsize=9.5)
    fig.text(0.01, -0.02, f"F = ICE PDP daily volume-weighted price (EIA); DA = PJM Western Hub peak average (HE08–23). "
             f"{len(s):,} delivery days. 95% intervals: ISO-week block bootstrap, {N_BOOT:,} draws.", fontsize=8.5, color="#555555")
    FIGURES_DIR.mkdir(exist_ok=True)
    fig.savefig(FIGURES_DIR / "premium.png", dpi=200, bbox_inches="tight")
    print("Saved", FIGURES_DIR / "premium.png")
