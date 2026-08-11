from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .models import MarketSnapshot


class MarketDataError(RuntimeError):
    pass


@dataclass
class PolygonMarketDataProvider:
    """Optional structured market-data adapter.

    Requires POLYGON_API_KEY. This is intentionally separate from the OpenAI key.
    The project still runs without it by accepting explicit market snapshots.
    """

    api_key: str

    @classmethod
    def from_env(cls) -> "PolygonMarketDataProvider":
        key = os.getenv("POLYGON_API_KEY")
        if not key:
            raise MarketDataError("POLYGON_API_KEY is not configured")
        return cls(api_key=key)

    def latest_price(self, ticker: str) -> MarketSnapshot:
        ticker = ticker.strip().upper()
        url = (
            "https://api.polygon.io/v2/last/trade/"
            + urllib.parse.quote(ticker)
            + "?apiKey="
            + urllib.parse.quote(self.api_key)
        )
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                payload = json.load(response)
        except Exception as exc:
            raise MarketDataError(f"market data request failed: {exc}") from exc
        result = payload.get("results") or {}
        price = result.get("p")
        if not price:
            raise MarketDataError("market data response did not contain a last-trade price")
        return MarketSnapshot(ticker=ticker, price=float(price), source="polygon_last_trade")
