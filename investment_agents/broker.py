from __future__ import annotations

from .config import Settings, settings
from .database import Database
from .models import Action, PaperOrder


class PaperBroker:
    """Approval-only paper broker. No network calls and no real money."""

    def __init__(self, db: Database, app_settings: Settings = settings):
        self.db = db
        self.settings = app_settings

    def approve_and_fill(self, proposal_id: int, fill_price: float) -> PaperOrder:
        proposal, decision, status = self.db.get_proposal(proposal_id)
        if status != "PENDING_APPROVAL":
            raise ValueError(f"proposal is not pending approval: {status}")
        if not decision.approved or decision.shares <= 0:
            raise ValueError("risk engine did not approve this proposal")
        if decision.action not in {Action.BUY, Action.SELL}:
            raise ValueError("only BUY or SELL proposals can be executed")
        if fill_price <= 0:
            raise ValueError("fill price must be positive")

        if decision.action == Action.BUY:
            if proposal.max_entry_price is not None and fill_price > proposal.max_entry_price:
                raise ValueError("paper fill price exceeds the proposal max-entry price")
            # A stale approval cannot silently balloon because the price moved.
            actual_notional = decision.shares * fill_price
            max_slippage_notional = max(decision.estimated_notional * 1.02, decision.estimated_notional + 1.0)
            if actual_notional > max_slippage_notional:
                raise ValueError("paper fill would exceed the 2% approval-slippage boundary; rerun the committee")

            portfolio = self.db.portfolio_snapshot()
            equity = portfolio.equity
            current = portfolio.position(proposal.ticker)
            current_value = current.market_value if current else 0.0
            resulting_weight = (current_value + actual_notional) / equity * 100.0 if equity > 0 else 100.0
            if resulting_weight > self.settings.max_single_name_weight_pct + 1e-8:
                raise ValueError("paper fill would exceed the single-name hard cap; rerun the committee")
            if actual_notional > equity * self.settings.max_trade_notional_pct / 100.0 + 1e-8:
                raise ValueError("paper fill would exceed the max trade-notional hard cap; rerun the committee")

        order = PaperOrder(
            proposal_id=proposal_id,
            ticker=proposal.ticker,
            side=decision.action.value,
            shares=decision.shares,
            fill_price=fill_price,
            notional=decision.shares * fill_price,
        )
        self.db.execute_paper_order(order)
        return order


class LiveBrokerDisabled:
    """Explicit safety barrier until a broker adapter is deliberately implemented."""

    def submit(self, *args, **kwargs):
        raise RuntimeError(
            "Live brokerage execution is not implemented in v0.1. "
            "Use PaperBroker. Adding a live broker requires a separate reviewed adapter and explicit enablement."
        )
