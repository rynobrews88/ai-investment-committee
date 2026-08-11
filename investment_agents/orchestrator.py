from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass

from agents import Runner, trace

from .agents import build_agents
from .config import Settings
from .database import Database
from .models import AnalystReport, MarketSnapshot, PortfolioSnapshot, RiskDecision, RiskReview, TradeProposal
from .risk_engine import apply_risk_rules


@dataclass
class CommitteeResult:
    run_id: int
    reports: list[AnalystReport]
    risk_review: RiskReview
    proposal: TradeProposal
    decision: RiskDecision
    proposal_id: int


def require_openai_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(
            "OPENAI_API_KEY is not available to this process. Put it in .env.local "
            "or set it in the environment on the machine running the app."
        )


async def _run_specialist(agent, prompt: str) -> AnalystReport:
    result = await Runner.run(agent, prompt, max_turns=8)
    report = result.final_output
    if not isinstance(report, AnalystReport):
        report = AnalystReport.model_validate(report)
    # Normalize identity in application code so metrics cannot fragment because
    # a model chose a slightly different label for itself.
    report.agent_name = agent.name
    return report


async def run_committee(
    *,
    market: MarketSnapshot,
    db: Database,
    settings: Settings,
    thesis: str = "Assess whether the portfolio should change its exposure to this security.",
) -> CommitteeResult:
    require_openai_key()
    agents = build_agents(settings)
    db.mark_price(market.ticker, market.price)
    portfolio = db.portfolio_snapshot()
    run_id = db.create_run(market)

    base_packet = {
        "ticker": market.ticker.upper(),
        "market_snapshot": market.model_dump(),
        "portfolio": portfolio.model_dump(),
        "portfolio_equity": portfolio.equity,
        "user_thesis_or_question": thesis,
    }

    try:
        with trace(workflow_name="Investment Committee", group_id=f"committee-run-{run_id}"):
            prompts = {
                "fundamental": "Analyze this security using current primary-source evidence where possible.\n" + json.dumps(base_packet),
                "macro": "Analyze macro and industry-cycle exposures relevant to this security.\n" + json.dumps(base_packet),
                "news": "Analyze current company news and dated catalysts relevant to this security.\n" + json.dumps(base_packet),
                "quant": "Analyze ONLY the supplied structured market snapshot; do not web search.\n" + json.dumps(base_packet),
            }
            specialist_results = await asyncio.gather(
                *[_run_specialist(agents[name], prompts[name]) for name in ("fundamental", "macro", "news", "quant")]
            )
            reports = list(specialist_results)
            for report in reports:
                db.save_report(run_id, report)

            risk_packet = {
                **base_packet,
                "specialist_reports": [report.model_dump() for report in reports],
            }
            risk_result = await Runner.run(
                agents["risk"],
                "Review this committee packet and issue a qualitative risk review.\n" + json.dumps(risk_packet),
                max_turns=6,
            )
            risk_review = risk_result.final_output
            if not isinstance(risk_review, RiskReview):
                risk_review = RiskReview.model_validate(risk_review)
            db.save_risk_review(run_id, risk_review)

            manager_packet = {
                **risk_packet,
                "risk_review": risk_review.model_dump(),
            }
            manager_result = await Runner.run(
                agents["manager"],
                "Synthesize this committee packet into one proposed portfolio action.\n" + json.dumps(manager_packet),
                max_turns=6,
            )
            proposal = manager_result.final_output
            if not isinstance(proposal, TradeProposal):
                proposal = TradeProposal.model_validate(proposal)
            proposal.ticker = market.ticker.upper()

            decision = apply_risk_rules(
                proposal=proposal,
                risk_review=risk_review,
                market=market,
                portfolio=portfolio,
                settings=settings,
            )
            proposal_id = db.save_proposal(run_id, proposal, decision)
            db.complete_run(run_id, "COMPLETE")
            return CommitteeResult(
                run_id=run_id,
                reports=reports,
                risk_review=risk_review,
                proposal=proposal,
                decision=decision,
                proposal_id=proposal_id,
            )
    except Exception:
        db.complete_run(run_id, "FAILED")
        raise
