from __future__ import annotations

from .models import MarketSnapshot


DEMO_MARKETS = {
    "AAPL": MarketSnapshot(
        ticker="AAPL",
        price=200.0,
        sma_20=198.0,
        sma_50=190.0,
        rsi_14=57.0,
        realized_vol_30d_pct=24.0,
        one_month_return_pct=3.0,
        three_month_return_pct=8.0,
        source="demo_fixture_not_live",
    ),
    "MSFT": MarketSnapshot(
        ticker="MSFT",
        price=500.0,
        sma_20=492.0,
        sma_50=475.0,
        rsi_14=61.0,
        realized_vol_30d_pct=22.0,
        one_month_return_pct=4.0,
        three_month_return_pct=10.0,
        source="demo_fixture_not_live",
    ),
}
