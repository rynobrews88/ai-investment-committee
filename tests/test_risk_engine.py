from investment_agents.config import Settings
from investment_agents.models import Action, MarketSnapshot, PortfolioSnapshot, Position, RiskReview, TradeProposal
from investment_agents.risk_engine import apply_risk_rules


def proposal(**overrides):
    data = dict(
        ticker="TEST",
        action=Action.BUY,
        confidence=0.8,
        target_weight_pct=7.0,
        max_entry_price=110.0,
        rationale="test",
    )
    data.update(overrides)
    return TradeProposal(**data)


def review(**overrides):
    data = dict(risk_score=0.25, veto=False, sizing_multiplier=0.9, summary="test")
    data.update(overrides)
    return RiskReview(**data)


def test_buy_is_capped_and_keeps_cash_reserve():
    settings = Settings()
    market = MarketSnapshot(ticker="TEST", price=100, realized_vol_30d_pct=20)
    portfolio = PortfolioSnapshot(cash=100_000, positions=[])
    decision = apply_risk_rules(
        proposal=proposal(), risk_review=review(), market=market, portfolio=portfolio, settings=settings
    )
    assert decision.approved
    assert decision.estimated_notional <= 4_000.01
    assert decision.final_target_weight_pct <= 8.0
    assert portfolio.cash - decision.estimated_notional >= 10_000


def test_risk_agent_veto_blocks_trade():
    settings = Settings()
    market = MarketSnapshot(ticker="TEST", price=100)
    portfolio = PortfolioSnapshot(cash=100_000, positions=[])
    decision = apply_risk_rules(
        proposal=proposal(),
        risk_review=review(veto=True, veto_reasons=["material unresolved accounting issue"]),
        market=market,
        portfolio=portfolio,
        settings=settings,
    )
    assert not decision.approved
    assert decision.shares == 0
    assert decision.hard_vetoes


def test_high_volatility_blocks_trade():
    settings = Settings()
    market = MarketSnapshot(ticker="TEST", price=100, realized_vol_30d_pct=150)
    portfolio = PortfolioSnapshot(cash=100_000, positions=[])
    decision = apply_risk_rules(
        proposal=proposal(), risk_review=review(), market=market, portfolio=portfolio, settings=settings
    )
    assert not decision.approved
    assert any("volatility" in reason.lower() for reason in decision.hard_vetoes)


def test_low_confidence_blocks_trade():
    settings = Settings()
    market = MarketSnapshot(ticker="TEST", price=100)
    portfolio = PortfolioSnapshot(cash=100_000, positions=[])
    decision = apply_risk_rules(
        proposal=proposal(confidence=0.4), risk_review=review(), market=market, portfolio=portfolio, settings=settings
    )
    assert not decision.approved


def test_sell_cannot_short():
    settings = Settings()
    market = MarketSnapshot(ticker="TEST", price=100)
    portfolio = PortfolioSnapshot(cash=100_000, positions=[])
    decision = apply_risk_rules(
        proposal=proposal(action=Action.SELL, target_weight_pct=0),
        risk_review=review(), market=market, portfolio=portfolio, settings=settings
    )
    assert not decision.approved
    assert any("short selling" in reason.lower() for reason in decision.hard_vetoes)


def test_sell_existing_position():
    settings = Settings()
    market = MarketSnapshot(ticker="TEST", price=100)
    portfolio = PortfolioSnapshot(cash=90_000, positions=[Position(ticker="TEST", shares=100, avg_cost=80, last_price=100)])
    decision = apply_risk_rules(
        proposal=proposal(action=Action.SELL, target_weight_pct=5),
        risk_review=review(), market=market, portfolio=portfolio, settings=settings
    )
    assert decision.approved
    assert decision.shares > 0


def test_high_volatility_does_not_block_risk_reducing_sell():
    settings = Settings()
    market = MarketSnapshot(ticker="TEST", price=100, realized_vol_30d_pct=180)
    portfolio = PortfolioSnapshot(cash=90_000, positions=[Position(ticker="TEST", shares=100, avg_cost=80, last_price=100)])
    decision = apply_risk_rules(
        proposal=proposal(action=Action.SELL, target_weight_pct=0, confidence=0.2),
        risk_review=review(veto=True, veto_reasons=["security risk is severe"]),
        market=market,
        portfolio=portfolio,
        settings=settings,
    )
    assert decision.approved
    assert decision.shares == 100
