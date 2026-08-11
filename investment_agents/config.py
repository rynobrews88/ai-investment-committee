from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


# Load .env.local first, then .env without overriding an existing environment variable.
load_dotenv(".env.local", override=False)
load_dotenv(".env", override=False)


@dataclass(frozen=True)
class Settings:
    specialist_model: str = os.getenv("SPECIALIST_MODEL", "gpt-5.6-terra")
    manager_model: str = os.getenv("MANAGER_MODEL", "gpt-5.6-sol")
    db_path: Path = Path(os.getenv("INVESTMENT_DB_PATH", "data/investment_agents.sqlite3"))
    starting_cash: float = float(os.getenv("STARTING_CASH", "100000"))
    enable_live_trading: bool = os.getenv("ENABLE_LIVE_TRADING", "0") == "1"

    # Hard risk limits. These are deliberately code-level, not model-level.
    max_single_name_weight_pct: float = 8.0
    max_trade_notional_pct: float = 4.0
    min_cash_weight_pct: float = 10.0
    max_realized_vol_30d_pct: float = 120.0
    min_committee_confidence: float = 0.55
    min_buy_target_weight_pct: float = 0.5


settings = Settings()
