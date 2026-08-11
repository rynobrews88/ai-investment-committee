"""Run a bounded paper-trading committee batch from a JSON market snapshot file.

Designed to be called by Task Scheduler/cron/Codex automation. It does NOT approve
or execute any trade. Example input: data/watchlist.example.json.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from investment_agents.config import settings
from investment_agents.database import Database
from investment_agents.models import MarketSnapshot
from investment_agents.orchestrator import run_committee


async def main(path: Path) -> None:
    payload = json.loads(path.read_text())
    db = Database(settings.db_path, starting_cash=settings.starting_cash)
    results = []
    for raw in payload:
        market = MarketSnapshot.model_validate(raw)
        result = await run_committee(market=market, db=db, settings=settings)
        results.append(
            {
                "ticker": market.ticker,
                "run_id": result.run_id,
                "proposal_id": result.proposal_id,
                "action": result.proposal.action.value,
                "approved_by_risk_engine": result.decision.approved,
                "human_approval_required": result.decision.approved and result.decision.action.value != "HOLD",
            }
        )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshot_file", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.snapshot_file))
