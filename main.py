from __future__ import annotations

import argparse
import asyncio
import json
import os

from investment_agents.broker import PaperBroker
from investment_agents.config import settings
from investment_agents.database import Database
from investment_agents.demo import DEMO_MARKETS
from investment_agents.models import MarketSnapshot
from investment_agents.orchestrator import run_committee


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AI Investment Committee (paper trading only)")
    sub = parser.add_subparsers(dest="command")

    analyze = sub.add_parser("analyze", help="Run the multi-agent committee")
    analyze.add_argument("ticker")
    analyze.add_argument("--price", type=float)
    analyze.add_argument("--sma20", type=float)
    analyze.add_argument("--sma50", type=float)
    analyze.add_argument("--rsi14", type=float)
    analyze.add_argument("--vol30", type=float, help="30-day realized volatility in percent")
    analyze.add_argument("--one-month-return", type=float)
    analyze.add_argument("--three-month-return", type=float)
    analyze.add_argument("--thesis", default="Assess whether the portfolio should change its exposure to this security.")
    analyze.add_argument("--demo", action="store_true", help="Use a clearly labeled non-live fixture for AAPL or MSFT")

    sub.add_parser("portfolio", help="Show paper portfolio")
    sub.add_parser("pending", help="Show proposals awaiting human approval")

    approve = sub.add_parser("approve", help="Approve and fill a PAPER proposal")
    approve.add_argument("proposal_id", type=int)
    approve.add_argument("--fill-price", type=float, required=True)

    reject = sub.add_parser("reject", help="Reject a pending proposal")
    reject.add_argument("proposal_id", type=int)

    evaluate = sub.add_parser("evaluate", help="Score analyst reports after an observed outcome")
    evaluate.add_argument("run_id", type=int)
    evaluate.add_argument("--realized-return-pct", type=float, required=True)

    sub.add_parser("metrics", help="Show per-agent historical scorecard")
    sub.add_parser("runs", help="Show recent committee runs")
    sub.add_parser("serve", help="Start the local review dashboard")
    return parser


def build_market(args: argparse.Namespace) -> MarketSnapshot:
    ticker = args.ticker.upper()
    if args.demo:
        if ticker not in DEMO_MARKETS:
            raise SystemExit("Demo fixtures are available only for AAPL and MSFT")
        return DEMO_MARKETS[ticker]
    if args.price is None:
        raise SystemExit("--price is required unless --demo is used")
    return MarketSnapshot(
        ticker=ticker,
        price=args.price,
        sma_20=args.sma20,
        sma_50=args.sma50,
        rsi_14=args.rsi14,
        realized_vol_30d_pct=args.vol30,
        one_month_return_pct=args.one_month_return,
        three_month_return_pct=args.three_month_return,
        source="cli_manual_snapshot",
    )


def print_json(value) -> None:
    if hasattr(value, "model_dump"):
        value = value.model_dump()
    print(json.dumps(value, indent=2, default=str))


async def do_analyze(args: argparse.Namespace, db: Database) -> None:
    market = build_market(args)
    result = await run_committee(
        market=market,
        db=db,
        settings=settings,
        thesis=args.thesis,
    )
    print_json(
        {
            "run_id": result.run_id,
            "proposal_id": result.proposal_id,
            "proposal": result.proposal.model_dump(),
            "risk_review": result.risk_review.model_dump(),
            "risk_decision": result.decision.model_dump(),
            "next_step": (
                f"Review proposal {result.proposal_id}; execute only with `python main.py approve {result.proposal_id} --fill-price <price>`"
                if result.decision.approved and result.decision.action.value != "HOLD"
                else "No executable proposal."
            ),
        }
    )


def serve() -> None:
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8421"))
    uvicorn.run("investment_agents.webapp:app", host=host, port=port, reload=False)


def cli() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if os.getenv("PORT") and args.command is None:
        serve()
        return
    if args.command is None:
        parser.print_help()
        return

    db = Database(settings.db_path, starting_cash=settings.starting_cash)
    broker = PaperBroker(db)

    if args.command == "analyze":
        asyncio.run(do_analyze(args, db))
    elif args.command == "portfolio":
        print_json(db.portfolio_snapshot())
    elif args.command == "pending":
        print_json(db.pending_proposals())
    elif args.command == "approve":
        print_json(broker.approve_and_fill(args.proposal_id, args.fill_price))
    elif args.command == "reject":
        db.reject_proposal(args.proposal_id)
        print(f"Rejected proposal {args.proposal_id}")
    elif args.command == "evaluate":
        count = db.evaluate_run(args.run_id, args.realized_return_pct)
        print(f"Evaluated {count} analyst reports for run {args.run_id}")
    elif args.command == "metrics":
        print_json(db.agent_metrics())
    elif args.command == "runs":
        print_json(db.recent_runs())
    elif args.command == "serve":
        serve()


if __name__ == "__main__":
    cli()
