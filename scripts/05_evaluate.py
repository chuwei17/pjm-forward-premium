"""Economics of each trading rule, per lot (800 MWh) and net of costs.

Headline period 2020-2025; 2026 (to 30 Oct) is reported separately because one cold-snap day dominates it.
Sharpe: mean / std of delivery-day P&L x sqrt(250), days without a trade count as 0.
Per year: total / number of calendar years. ARR = per-year P&L / $427k capital per lot (README, Capital).
Max drawdown: largest fall of cumulative P&L from a previous peak (starting from 0), in $ and as % of capital.

Outputs
  results/premium_2019_2024.csv     the premium itself: always trading, per MWh (no model)
  results/strategies_2020_2025.csv  every rule: Sharpe, $k / yr, ARR, max drawdown, days traded
  results/ridge_by_year.csv         main rule by year, 2020-2026
  results/vs_always_sell.csv        total difference to always selling, 95% weekly-block interval
  results/risk.csv                  tail risk of the main rule, 2020-2025 and 2020-2026
  results/forecast_skill.csv        how good the ridge forecast is, and how often its trades win, by year
  results/ridge_coefficients.csv    what the ridge model learned: coefficient of every yearly fit, ranked
  $PREMIUM_OUT_DIR/daily_pnl.csv     (not published; used by 06_figures.py)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import skew, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from premium.config import OUT_DIR, RESULTS_DIR, COSTS, MAIN_COST, CAPITAL, HEADLINE, LOT  # noqa: E402
from premium.models import positions  # noqa: E402
from premium.metrics import daily_pnl, sharpe, drawdown, var_cvar, block_ci_sum, block_ci_mean  # noqa: E402

LABELS = {"ridge": "Ridge, selective", "trees": "Boosted trees", "mlp": "Neural net (MLP)",
          "logit": "Logistic (direction)", "always_sell": "Always sell", "tail_filter": "Extreme-day filter"}


def summary(v, years):
    dd = drawdown(v.to_numpy())
    per_year = v.sum() / years
    return {"sharpe": sharpe(v), "net_k_per_year": per_year / 1e3, "arr": per_year / CAPITAL,
            "max_drawdown_k": dd.max() / 1e3, "max_drawdown_pct_capital": dd.max() / CAPITAL,
            "days_traded": None, "worst_day_k": v.min() / 1e3}


if __name__ == "__main__":
    RESULTS_DIR.mkdir(exist_ok=True)
    feat = pd.read_csv(OUT_DIR / "features.csv", index_col=0, parse_dates=[0]).sort_index()
    pred = pd.read_csv(OUT_DIR / "predictions.csv", index_col=0, parse_dates=[0]).sort_index()
    y, idx = pred["y"].to_numpy(), pred.index

    # ---- 1. the premium itself, 2019-2024, always trading, $/MWh ----
    p = feat[feat.index.year <= 2024]
    legs = {"Sell PDP only (F - RT)": p.F_RT, "DEC only (RT - DA)": p.RT_DA,
            "Sell PDP + DEC (F - DA), zero cost": -p.y, f"Sell PDP + DEC (F - DA), cost {MAIN_COST}": -p.y - MAIN_COST}
    rows = []
    for k, v in legs.items():
        lo, hi = block_ci_mean(v.to_numpy(), v.index)
        rows.append({"position": k, "days": len(v), "mean": v.mean(), "ci95_low": lo, "ci95_high": hi, "std": v.std(),
                     "worst_day": v.min(), "sharpe": sharpe(v), "share_positive": (v > 0).mean(), "skew": skew(v)})
    t1 = pd.DataFrame(rows)

    # ---- daily P&L of every rule ----
    pnl = {}
    for c in COSTS:
        for name, x in positions({k: pred[k].to_numpy() for k in pred.columns}, c).items():
            if c != MAIN_COST and name != "ridge":
                continue
            pnl[name if c == MAIN_COST else f"{name}_c{c}"] = pd.Series(daily_pnl(x, y, c), index=idx)
            pnl[f"pos:{name if c == MAIN_COST else f'{name}_c{c}'}"] = pd.Series(x, index=idx)
    daily = pd.DataFrame(pnl)
    daily.to_csv(OUT_DIR / "daily_pnl.csv")
    rules = [k for k in daily.columns if not k.startswith("pos:")]
    head = (idx.year >= HEADLINE[0]) & (idx.year <= HEADLINE[1])
    n_years = HEADLINE[1] - HEADLINE[0] + 1

    # ---- 2. strategies, 2020-2025 ----
    order = ["ridge", f"ridge_c{COSTS[1]}", "trees", "mlp", "logit", "always_sell", "tail_filter"]
    rows = []
    for k in [r for r in order if r in rules]:
        s = summary(daily.loc[head, k], n_years)
        s["days_traded"] = int((daily.loc[head, f"pos:{k}"] != 0).sum())
        base = k.split("_c")[0]
        rows.append({"strategy": LABELS.get(base, base) + (f" (c = {COSTS[1]})" if "_c" in k else ""),
                     "cost": COSTS[1] if "_c" in k else MAIN_COST, **s})
    t2 = pd.DataFrame(rows)

    # ---- 3. main rule by year ----
    rows = []
    for Y in sorted(set(idx.year)):
        v = daily.loc[idx.year == Y, "ridge"]
        rows.append({"year": Y, "days_traded": int((daily.loc[idx.year == Y, "pos:ridge"] != 0).sum()),
                     "net_k": v.sum() / 1e3, "arr": v.sum() / CAPITAL, "sharpe": sharpe(v)})
    t3 = pd.DataFrame(rows)

    # ---- 4. difference to always selling ----
    rows = []
    for k in [r for r in order if r in rules and r not in ("always_sell", f"ridge_c{COSTS[1]}")]:
        for lab, msk in (("2020-2025", head), ("2020-2026", np.ones(len(idx), bool))):
            dv = (daily.loc[msk, k] - daily.loc[msk, "always_sell"]).to_numpy()
            lo, hi = block_ci_sum(dv, idx[msk])
            rows.append({"strategy": LABELS[k], "period": lab, "diff_total_k": dv.sum() / 1e3,
                         "ci95_low_k": lo / 1e3, "ci95_high_k": hi / 1e3})
    t4 = pd.DataFrame(rows)

    # ---- 5. tail risk of the main rule ----
    rows = []
    for lab, msk in (("2020-2025", head), ("2020-2026", np.ones(len(idx), bool))):
        v = daily.loc[msk, "ridge"]
        dd = drawdown(v.to_numpy()); i_tr = int(dd.argmax())
        cum = v.cumsum().to_numpy(); i_pk = int(np.argmax(cum[:i_tr + 1])) if cum[:i_tr + 1].max() > 0 else 0
        back = np.where(cum[i_tr:] >= cum[i_pk])[0]
        var5, cvar5 = var_cvar(v.to_numpy())
        rows.append({"period": lab, "worst_day_k": v.min() / 1e3, "var5_k": var5 / 1e3, "cvar5_k": cvar5 / 1e3,
                     "max_drawdown_k": dd.max() / 1e3, "max_drawdown_pct_capital": dd.max() / CAPITAL,
                     "peak": f"{v.index[i_pk]:%Y-%m-%d}", "trough": f"{v.index[i_tr]:%Y-%m-%d}",
                     "recovered": f"{v.index[i_tr + back[0]]:%Y-%m-%d}" if len(back) else "not yet",
                     "skew": skew(v), "days_losing_over_50k": int((v < -50_000).sum())})
    t5 = pd.DataFrame(rows)

    # ---- 6. forecast skill and hit rates of the main rule ----
    prem, f = -y, pred["ridge"].to_numpy()
    sold = f < -MAIN_COST
    rows = []
    for lab, m in [(str(Y), idx.year == Y) for Y in sorted(set(idx.year))] + [("2020-2025", head)]:
        rows.append({"period": lab, "days": int(m.sum()),
                     "spearman": spearmanr(f[m], y[m]).correlation,                      # ranking of the days
                     "sign_hit_rate": np.mean(np.sign(f[m]) == np.sign(y[m])),           # direction of F - DA
                     "days_sold": int((sold & m).sum()),
                     "win_rate_sold": np.mean(prem[sold & m] > MAIN_COST),               # premium > cost when sold
                     "win_rate_every_day": np.mean(prem[m] > MAIN_COST),                 # same, if selling every day
                     "mean_premium_sold": prem[sold & m].mean(), "mean_premium_skipped": prem[~sold & m].mean()})
    t6 = pd.DataFrame(rows)

    # ---- 7. what the ridge model learned ----
    co = pd.read_csv(OUT_DIR / "ridge_coefficients.csv", index_col=0)
    last = co.columns[-1]
    t7 = co.assign(same_sign_as_last_fit=np.sign(co).eq(np.sign(co[last]), axis=0).sum(axis=1).astype(str) + f"/{co.shape[1]}")
    t7 = t7.reindex(co[last].abs().sort_values(ascending=False).index).rename_axis("feature").reset_index()

    pd.set_option("display.width", 220)
    for name, t in (("premium_2019_2024", t1), ("strategies_2020_2025", t2), ("ridge_by_year", t3),
                    ("vs_always_sell", t4), ("risk", t5), ("forecast_skill", t6), ("ridge_coefficients", t7)):
        t = t.round(4)
        t.to_csv(RESULTS_DIR / f"{name}.csv", index=False)
        print(f"\n{name}:\n{t.to_string(index=False)}")
    print("\nSaved to", RESULTS_DIR)
