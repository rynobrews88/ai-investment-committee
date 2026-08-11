from investment_agents.models import TradeProposal


def test_ticker_normalizes():
    p = TradeProposal(ticker=" msft ", action="HOLD", confidence=0.7, target_weight_pct=0, rationale="test")
    assert p.ticker == "MSFT"
