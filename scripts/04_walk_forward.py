"""Walk-forward forecasts: for each test year (2020..2026), fit every model on ALL earlier delivery days and
predict the test year. Nothing is tuned on test years.

Output:  $PREMIUM_OUT_DIR/predictions.csv     (not published)
         $PREMIUM_OUT_DIR/ridge_coefficients.csv  (one column per yearly fit; copied to results/ by 05)
Run time: a few minutes on a laptop (the MLP, 5 seeds x 7 years, is the slow part). Add --no-mlp to skip it.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from premium.config import OUT_DIR, TEST_YEARS  # noqa: E402
from premium.features import FEATURES  # noqa: E402
from premium.models import fit_predict, ridge_coefficients  # noqa: E402

if __name__ == "__main__":
    with_mlp = "--no-mlp" not in sys.argv
    d = pd.read_csv(OUT_DIR / "features.csv", index_col=0, parse_dates=[0]).sort_index()
    out, coefs = [], {}
    for Y in TEST_YEARS:
        train, test = d[d.index.year < Y], d[d.index.year == Y]
        p = fit_predict(train, test, FEATURES, with_mlp=with_mlp)
        out.append(pd.DataFrame(p, index=test.index).assign(y=test["y"]))
        coefs[f"fit_for_{Y}"] = ridge_coefficients(train, FEATURES)
        print(f"test {Y}: {len(test)} days, trained on {len(train)} ({train.index[0]:%Y-%m-%d} .. "
              f"{train.index[-1]:%Y-%m-%d}), ridge alpha {p['ridge_alpha'][0]:g}", flush=True)
    pd.concat(out).to_csv(OUT_DIR / "predictions.csv")
    pd.DataFrame(coefs).to_csv(OUT_DIR / "ridge_coefficients.csv")
    print("Saved", OUT_DIR / "predictions.csv")
