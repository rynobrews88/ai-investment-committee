from pathlib import Path

from investment_agents.broker import PaperBroker
from investment_agents.database import Database
from investment_agents.models import Action, MarketSnapshot, RiskDecision, TradeProposal


def test_human_approval_paper_fill(tmp_path: Path):
    db = Database(tmp_path / "test.sqlite3", starting_cash=100_000)
    run_id = db.create_run(MarketSnapshot(ticker="TEST", price=100))
    proposal = TradeProposal(
        ticker="TEST",
        action=Action.BUY,
        confidence=0.8,
        target_weight_pct=4,
        max_entry_price=101,
        rationale="test",
    )
    decision = RiskDecision(
        approved=True,
        action=Action.BUY,
        ticker="TEST",
        shares=40,
        estimated_notional=4000,
        final_target_weight_pct=4,
    )
    proposal_id = db.save_proposal(run_id, proposal, decision)
    broker = PaperBroker(db)
    order = broker.approve_and_fill(proposal_id, 100)
    assert order.status == "FILLED"
    portfolio = db.portfolio_snapshot()
    assert portfolio.cash == 96_000
    assert portfolio.position("TEST").shares == 40


def test_reject_prevents_fill(tmp_path: Path):
    db = Database(tmp_path / "test.sqlite3", starting_cash=100_000)
    run_id = db.create_run(MarketSnapshot(ticker="TEST", price=100))
    proposal = TradeProposal(
        ticker="TEST", action=Action.BUY, confidence=0.8, target_weight_pct=4, rationale="test"
    )
    decision = RiskDecision(
        approved=True, action=Action.BUY, ticker="TEST", shares=40, estimated_notional=4000, final_target_weight_pct=4
    )
    proposal_id = db.save_proposal(run_id, proposal, decision)
    db.reject_proposal(proposal_id)
    try:
        PaperBroker(db).approve_and_fill(proposal_id, 100)
        assert False, "expected fill to fail"
    except ValueError:
        pass


def test_buy_fill_slippage_requires_rerun(tmp_path: Path):
    db = Database(tmp_path / "test.sqlite3", starting_cash=100_000)
    run_id = db.create_run(MarketSnapshot(ticker="TEST", price=100))
    proposal = TradeProposal(
        ticker="TEST", action=Action.BUY, confidence=0.8, target_weight_pct=4, max_entry_price=200, rationale="test"
    )
    decision = RiskDecision(
        approved=True, action=Action.BUY, ticker="TEST", shares=40, estimated_notional=4000, final_target_weight_pct=4
    )
    proposal_id = db.save_proposal(run_id, proposal, decision)
    try:
        PaperBroker(db).approve_and_fill(proposal_id, 110)
        assert False, "expected stale approval to fail"
    except ValueError as exc:
        assert "slippage" in str(exc).lower()
