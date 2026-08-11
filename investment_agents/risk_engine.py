from __future__ import annotations

import math

from .config import Settings
from .models import Action, MarketSnapshot, PortfolioSnapshot, RiskDecision, RiskReview, TradeProposal


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def apply_risk_rules(
    *,
    proposal: TradeProposal,
    risk_review: RiskReview,
    market: MarketSnapshot,
    portfolio: PortfolioSnapshot,
    settings: Settings,
) -> RiskDecision:
    """Apply deterministic, non-LLM risk controls and compute executable paper size.

    The model may request a target weight, but it cannot exceed hard caps. The
    qualitative risk agent can only reduce sizing through `sizing_multiplier`.
    """
    ticker = proposal.ticker.upper()
    reasons: list[str] = []
    vetoes: list[str] = []

    if proposal.action == Action.HOLD:
        return RiskDecision(
            approved=False,
            action=Action.HOLD,
            ticker=ticker,
            shares=0.0,
            estimated_notional=0.0,
            final_target_weight_pct=0.0,
            reasons=["Portfolio manager recommended HOLD."],
        )

    # BUYs face the strictest evidence/volatility gates. Risk-reducing SELLs are
    # not blocked merely because confidence is low or volatility is high.
    if proposal.action == Action.BUY:
        if risk_review.veto:
            vetoes.extend(risk_review.veto_reasons or ["Qualitative risk review issued a veto."])

        if proposal.confidence < settings.min_committee_confidence:
            vetoes.append(
                f"Committee confidence {proposal.confidence:.2f} is below minimum {settings.min_committee_confidence:.2f}."
            )

        if market.realized_vol_30d_pct is not None and market.realized_vol_30d_pct > settings.max_realized_vol_30d_pct:
            vetoes.append(
                f"30-day realized volatility {market.realized_vol_30d_pct:.1f}% exceeds hard limit {settings.max_realized_vol_30d_pct:.1f}%."
            )

    equity = portfolio.equity
    if equity <= 0:
        vetoes.append("Portfolio equity is non-positive.")
        equity = 1.0

    current = portfolio.position(ticker)
    current_value = current.market_value if current else 0.0
    current_weight_pct = current_value / equity * 100.0

    if proposal.action == Action.SELL:
        if current is None or current.shares <= 0:
            vetoes.append("Cannot sell a position that is not held; short selling is disabled.")
            return RiskDecision(
                approved=False,
                action=Action.SELL,
                ticker=ticker,
                shares=0.0,
                estimated_notional=0.0,
                final_target_weight_pct=0.0,
                reasons=reasons,
                hard_vetoes=vetoes,
            )
        target_weight = _clamp(proposal.target_weight_pct, 0.0, current_weight_pct)
        target_value = equity * target_weight / 100.0
        sell_value = max(0.0, current_value - target_value)
        shares = min(current.shares, math.floor((sell_value / market.price) * 10000) / 10000)
        if shares <= 0:
            return RiskDecision(
                approved=False,
                action=Action.HOLD,
                ticker=ticker,
                shares=0.0,
                estimated_notional=0.0,
                final_target_weight_pct=current_weight_pct,
                reasons=["Requested sell target does not reduce the current position."],
                hard_vetoes=vetoes,
            )
        return RiskDecision(
            approved=not vetoes,
            action=Action.SELL,
            ticker=ticker,
            shares=shares if not vetoes else 0.0,
            estimated_notional=shares * market.price if not vetoes else 0.0,
            final_target_weight_pct=target_weight,
            reasons=[f"Reduce position from {current_weight_pct:.2f}% toward {target_weight:.2f}%."],
            hard_vetoes=vetoes,
        )

    # BUY sizing. Qualitative review may only shrink the model's target.
    model_target = min(proposal.target_weight_pct, settings.max_single_name_weight_pct)
    risk_adjusted_target = model_target * _clamp(risk_review.sizing_multiplier, 0.0, 1.0)

    # Lower qualitative risk and higher confidence can earn more size, but never
    # above the manager request or hard single-name cap.
    systematic_cap = settings.max_single_name_weight_pct * proposal.confidence * (1.0 - 0.65 * risk_review.risk_score)
    final_target = min(model_target, risk_adjusted_target, systematic_cap, settings.max_single_name_weight_pct)
    final_target = max(0.0, final_target)

    if final_target < settings.min_buy_target_weight_pct:
        vetoes.append(
            f"Risk-adjusted target {final_target:.2f}% is below minimum actionable weight {settings.min_buy_target_weight_pct:.2f}%."
        )

    desired_value = equity * final_target / 100.0
    incremental_value = max(0.0, desired_value - current_value)
    max_trade_value = equity * settings.max_trade_notional_pct / 100.0
    incremental_value = min(incremental_value, max_trade_value)

    min_cash_after = equity * settings.min_cash_weight_pct / 100.0
    cash_available = max(0.0, portfolio.cash - min_cash_after)
    incremental_value = min(incremental_value, cash_available)

    if incremental_value <= 0:
        vetoes.append("No buying capacity remains after cash-reserve and position limits.")

    shares = math.floor((incremental_value / market.price) * 10000) / 10000 if incremental_value > 0 else 0.0
    if shares <= 0:
        vetoes.append("Calculated share quantity is zero after risk sizing.")

    resulting_value = current_value + shares * market.price
    resulting_weight = resulting_value / equity * 100.0
    if resulting_weight > settings.max_single_name_weight_pct + 1e-8:
        vetoes.append("Resulting position would exceed the single-name hard cap.")

    if proposal.max_entry_price is not None and market.price > proposal.max_entry_price:
        vetoes.append(
            f"Current price {market.price:.2f} exceeds manager max entry price {proposal.max_entry_price:.2f}."
        )

    reasons.append(
        f"Model target {proposal.target_weight_pct:.2f}% was constrained to {resulting_weight:.2f}% after deterministic risk sizing."
    )
    reasons.append(
        f"Cash reserve floor: {settings.min_cash_weight_pct:.1f}%; single-name cap: {settings.max_single_name_weight_pct:.1f}%; max trade: {settings.max_trade_notional_pct:.1f}% of equity."
    )

    return RiskDecision(
        approved=not vetoes,
        action=Action.BUY,
        ticker=ticker,
        shares=shares if not vetoes else 0.0,
        estimated_notional=shares * market.price if not vetoes else 0.0,
        final_target_weight_pct=resulting_weight if not vetoes else current_weight_pct,
        reasons=reasons,
        hard_vetoes=vetoes,
    )
