"""Forecasting models and trading rules. All settings are fixed in advance.

Common preprocessing (fit on the training years only): median imputation + missing-value indicators +
standardization. Regression targets are winsorized at the training 2.5% / 97.5% quantiles.

  ridge   RidgeCV, 21 alphas in [1e-1, 1e4], leave-one-out CV inside the training set    (main model)
  trees   gradient-boosted MEDIAN of y (depth 3, 200 trees, learning rate 0.05, >= 20 days per leaf)
  logit   L2 logistic regression (C = 0.1) for P(y > 0)
  tail    boosted classifier (depth 2) for P(y > 10): a large pay-out day for the seller
  mlp     two hidden layers (32, 16), ReLU, Adam (lr 1e-3, batch 32, L2 1e-3); early stopping on the LAST 20%
          of training days (time order kept, patience 25, at most 500 epochs); mean of 5 seeds
"""
import copy
import warnings

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .config import RIDGE_ALPHAS, WINSOR, MLP_SEEDS

TAIL = 10.0                                   # $/MWh: DA - F above this is a pay-out day


def preprocess():
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler())


def fit_mlp(X, y, seed, alpha=1e-3):
    """Two hidden layers; early stopping on the last 20% of training days (time order kept)."""
    n_val = max(int(0.2 * len(y)), 20)
    Xa, ya, Xv, yv = X[:-n_val], y[:-n_val], X[-n_val:], y[-n_val:]
    m = MLPRegressor(hidden_layer_sizes=(32, 16), activation="relu", solver="adam", learning_rate_init=1e-3,
                     batch_size=32, alpha=alpha, max_iter=1, warm_start=True, shuffle=True, random_state=seed)
    best, best_loss, wait = None, np.inf, 0
    for _ in range(500):
        m.fit(Xa, ya)                                       # one epoch
        loss = np.mean((m.predict(Xv) - yv) ** 2)
        if loss < best_loss - 1e-9:
            best, best_loss, wait = copy.deepcopy(m), loss, 0
        else:
            wait += 1
            if wait >= 25:
                break
    return best


def fit_predict(train, test, cols, with_mlp=True):
    """Fit every model on `train`, predict `test`. Returns a dict of arrays, one value per test day."""
    warnings.filterwarnings("ignore")
    cols = [c for c in cols if train[c].notna().any()]
    Xtr, Xte, y = train[cols].to_numpy(float), test[cols].to_numpy(float), train["y"].to_numpy()
    yw = np.clip(y, *np.quantile(y, WINSOR))
    linear = lambda model: make_pipeline(preprocess(), model)

    ridge = linear(RidgeCV(alphas=RIDGE_ALPHAS)).fit(Xtr, yw)
    trees = HistGradientBoostingRegressor(loss="quantile", quantile=0.5, max_depth=3, max_iter=200,
                                          learning_rate=0.05, min_samples_leaf=20, random_state=0).fit(Xtr, y)
    logit = linear(LogisticRegression(C=0.1, max_iter=2000)).fit(Xtr, (y > 0).astype(int))
    tail = HistGradientBoostingClassifier(max_depth=2, max_iter=150, learning_rate=0.05, min_samples_leaf=20,
                                          random_state=0).fit(Xtr, (y > TAIL).astype(int))
    out = {"ridge": ridge.predict(Xte), "trees": trees.predict(Xte), "p_up": logit.predict_proba(Xte)[:, 1],
           "p_tail": tail.predict_proba(Xte)[:, 1], "tail_rate": np.full(len(test), (y > TAIL).mean()),
           "ridge_alpha": np.full(len(test), ridge[-1].alpha_)}
    if with_mlp:
        P = preprocess().fit(Xtr)
        Ztr, Zte = P.transform(Xtr), P.transform(Xte)
        out["mlp"] = np.mean([fit_mlp(Ztr, yw, s).predict(Zte) for s in MLP_SEEDS], axis=0)
    return out


def positions(pred, c):
    """Position per day for each rule: +1 = sell 1 lot on ICE + DEC (earns F - DA), -1 = the reverse, 0 = none."""
    n = len(pred["ridge"])
    pos = {"always_sell": np.ones(n),
           "ridge": (pred["ridge"] < -c).astype(float),                  # sell only if forecast premium > cost
           "trees": (pred["trees"] < -c).astype(float),
           "logit": np.where(pred["p_up"] > 0.6, -1.0, np.where(pred["p_up"] < 0.4, 1.0, 0.0)),
           "tail_filter": (pred["p_tail"] <= 2 * pred["tail_rate"]).astype(float)}
    if "mlp" in pred:
        pos["mlp"] = (pred["mlp"] < -c).astype(float)
    return pos


def ridge_coefficients(train, cols):
    """Coefficients of the main ridge model, in $/MWh of the PREMIUM F - DA per 1 standard deviation of each
    feature (the model forecasts y = DA - F, so the sign is flipped). Missing-value indicators are left out."""
    cols = [c for c in cols if train[c].notna().any()]
    y = train["y"].to_numpy()
    ridge = make_pipeline(preprocess(), RidgeCV(alphas=RIDGE_ALPHAS)).fit(
        train[cols].to_numpy(float), np.clip(y, *np.quantile(y, WINSOR)))
    import pandas as pd
    return pd.Series(-ridge[-1].coef_[:len(cols)], index=cols)
