from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Stance(str, Enum):
    BULLISH = "bullish"
    NEUTRAL = "neutral"
    BEARISH = "bearish"


class Action(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class AnalystReport(BaseModel):
    agent_name: str
    stance: Stance
    confidence: float = Field(ge=0.0, le=1.0)
    expected_return_pct: float = Field(ge=-100.0, le=500.0)
    horizon_days: int = Field(ge=1, le=3650)
    summary: str
    evidence: list[str] = Field(default_factory=list, max_length=12)
    risks: list[str] = Field(default_factory=list, max_length=12)
    data_gaps: list[str] = Field(default_factory=list, max_length=12)


class RiskReview(BaseModel):
    risk_score: float = Field(
        ge=0.0,
        le=1.0,
        description="0 is comparatively low risk, 1 is comparatively high risk.",
    )
    veto: bool = False
    veto_reasons: list[str] = Field(default_factory=list, max_length=10)
    sizing_multiplier: float = Field(
        ge=0.0,
        le=1.0,
        description="May only reduce deterministic sizing, never increase hard caps.",
    )
    summary: str


class TradeProposal(BaseModel):
    ticker: str
    action: Action
    confidence: float = Field(ge=0.0, le=1.0)
    target_weight_pct: float = Field(ge=0.0, le=100.0)
    max_entry_price: float | None = Field(default=None, gt=0)
    rationale: str
    catalysts: list[str] = Field(default_factory=list, max_length=10)
    key_risks: list[str] = Field(default_factory=list, max_length=10)
    dissenting_views: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        value = value.strip().upper()
        if not value or len(value) > 15:
            raise ValueError("ticker must be between 1 and 15 characters")
        return value


class MarketSnapshot(BaseModel):
    ticker: str
    price: float = Field(gt=0)
    as_of: str = Field(default_factory=utc_now_iso)
    sma_20: float | None = None
    sma_50: float | None = None
    rsi_14: float | None = Field(default=None, ge=0, le=100)
    realized_vol_30d_pct: float | None = Field(default=None, ge=0)
    one_month_return_pct: float | None = None
    three_month_return_pct: float | None = None
    source: str = "user_or_provider"


class Position(BaseModel):
    ticker: str
    shares: float = Field(ge=0)
    avg_cost: float = Field(ge=0)
    last_price: float = Field(gt=0)

    @property
    def market_value(self) -> float:
        return self.shares * self.last_price


class PortfolioSnapshot(BaseModel):
    cash: float = Field(ge=0)
    positions: list[Position] = Field(default_factory=list)

    @property
    def equity(self) -> float:
        return self.cash + sum(position.market_value for position in self.positions)

    def position(self, ticker: str) -> Position | None:
        ticker = ticker.upper()
        return next((p for p in self.positions if p.ticker.upper() == ticker), None)


class RiskDecision(BaseModel):
    approved: bool
    action: Action
    ticker: str
    shares: float = Field(ge=0)
    estimated_notional: float = Field(ge=0)
    final_target_weight_pct: float = Field(ge=0, le=100)
    reasons: list[str] = Field(default_factory=list)
    hard_vetoes: list[str] = Field(default_factory=list)


class PaperOrder(BaseModel):
    proposal_id: int
    ticker: str
    side: Literal["BUY", "SELL"]
    shares: float = Field(gt=0)
    fill_price: float = Field(gt=0)
    notional: float = Field(gt=0)
    status: Literal["FILLED"] = "FILLED"
