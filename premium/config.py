"""Settings shared by all scripts.

Paths come from environment variables, so nothing machine-specific is in the code:
  PREMIUM_DATA_DIR  raw downloads (PJM, EIA)   default ./data     (git-ignored)
  PREMIUM_OUT_DIR   intermediate files          default ./outputs  (git-ignored)
Only aggregate tables (./results) and figures (./figures) are published.
"""
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("PREMIUM_DATA_DIR", ROOT / "data"))
OUT_DIR = Path(os.environ.get("PREMIUM_OUT_DIR", ROOT / "outputs"))
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"

# Market
HUB_ID = 51288                         # PJM Western Hub
ICE_HUB = "PJM WH Real Time Peak"      # EIA's name for the ICE next-day product (PDP)
TZ = "America/New_York"
PEAK = slice(7, 23)                    # hours beginning 07:00..22:00 EPT = HE08..HE23
FIRST_DAY, LAST_DAY = "2019-01-01", "2026-10-31"

# Trade
LOT = 800                              # MWh per lot (50 MW x 16 peak hours)
COSTS = (0.65, 1.05)                   # all-in cost per MWh traded: central and high estimate
MAIN_COST = 0.65
TEST_YEARS = (2020, 2021, 2022, 2023, 2024, 2025, 2026)   # each fit on ALL earlier delivery days
HEADLINE = (2020, 2025)                # headline period; 2026 (to 30 Oct, the last delivery day with data) is reported separately
CAPITAL = 427_000                      # $ per lot, see README (Capital)
DAYS_PER_YEAR = 250                    # Sharpe annualization: sqrt(250) on delivery-day P&L

# Models (fixed in advance; nothing is tuned on test years)
RIDGE_ALPHAS = np.logspace(-1, 4, 21)
WINSOR = (0.025, 0.975)
MLP_SEEDS = (0, 1, 2, 3, 4)
N_BOOT = 3000
