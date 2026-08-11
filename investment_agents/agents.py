from __future__ import annotations

from agents import Agent, WebSearchTool

from .config import Settings
from .models import AnalystReport, RiskReview, TradeProposal
from .prompts import FUNDAMENTAL_PROMPT, MACRO_PROMPT, MANAGER_PROMPT, NEWS_PROMPT, QUANT_PROMPT, RISK_PROMPT


def build_agents(settings: Settings) -> dict[str, Agent]:
    web_tool = WebSearchTool(search_context_size="medium")

    fundamental = Agent(
        name="Fundamental Analyst",
        instructions=FUNDAMENTAL_PROMPT,
        model=settings.specialist_model,
        tools=[web_tool],
        output_type=AnalystReport,
    )
    macro = Agent(
        name="Macro Analyst",
        instructions=MACRO_PROMPT,
        model=settings.specialist_model,
        tools=[web_tool],
        output_type=AnalystReport,
    )
    news = Agent(
        name="News & Catalyst Analyst",
        instructions=NEWS_PROMPT,
        model=settings.specialist_model,
        tools=[web_tool],
        output_type=AnalystReport,
    )
    quant = Agent(
        name="Quantitative Analyst",
        instructions=QUANT_PROMPT,
        model=settings.specialist_model,
        output_type=AnalystReport,
    )
    risk = Agent(
        name="Risk Officer",
        instructions=RISK_PROMPT,
        model=settings.specialist_model,
        output_type=RiskReview,
    )
    manager = Agent(
        name="Portfolio Manager",
        instructions=MANAGER_PROMPT,
        model=settings.manager_model,
        output_type=TradeProposal,
    )
    return {
        "fundamental": fundamental,
        "macro": macro,
        "news": news,
        "quant": quant,
        "risk": risk,
        "manager": manager,
    }
