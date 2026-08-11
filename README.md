# AI Investment Agents

A paper-trading, multi-agent investment committee built with the OpenAI Agents SDK.

## What it does

- Runs **Fundamental**, **Macro**, **News/Catalyst**, and **Quantitative** specialist agents in parallel.
- Sends their reports to a qualitative **Risk Officer**.
- Sends the complete packet to a **Portfolio Manager** for a BUY / SELL / HOLD proposal.
- Applies a **deterministic risk engine** after the model output.
- Stores every report, proposal, decision, order, and outcome in SQLite.
- Requires **explicit human approval** before any paper order is filled.
- Tracks per-agent historical hit rate and a simple confidence-weighted outcome score.
- Includes a local review dashboard and a batch runner suitable for Task Scheduler / cron / Codex automation.
- Does **not** implement live brokerage execution.

This is research and engineering software, not financial advice.

## Safety model

The model cannot override these code-level rules:

- maximum single-name weight: 8%
- maximum one-trade notional: 4% of portfolio equity
- minimum cash reserve: 10%
- no short selling
- minimum committee confidence: 55%
- extreme-volatility hard stop
- qualitative risk review can only reduce size, never increase hard caps
- every executable proposal stops at `PENDING_APPROVAL`

Live broker execution is deliberately absent in v0.1.

## Architecture

![Agent interactions](docs/agent-interactions.png)

![Run sequence](docs/agent-sequence.png)

## Setup

Python 3.11+ and `uv` are recommended.

```bash
uv sync --extra dev
```

Create a local environment file on the machine that will run the app:

```bash
cp .env.example .env.local
```

Place your project-specific OpenAI key in `.env.local` as `OPENAI_API_KEY`. Never commit that file.

## Run a committee

Use a current structured price plus any indicators you already have:

```bash
uv run python main.py analyze MSFT \
  --price 500 \
  --sma20 492 \
  --sma50 475 \
  --rsi14 61 \
  --vol30 22
```

For wiring/smoke purposes only, two explicitly non-live fixture snapshots exist:

```bash
uv run python main.py analyze MSFT --demo
```

The web-enabled specialists can research current fundamentals, macro conditions, and news. The quant agent is intentionally constrained to the structured snapshot you supply so it cannot invent market prices or indicators.

## Human approval workflow

List proposals that passed the risk engine:

```bash
uv run python main.py pending
```

Approve a **paper** trade:

```bash
uv run python main.py approve 12 --fill-price 501.25
```

Reject it:

```bash
uv run python main.py reject 12
```

The `approve` command never reaches a real broker. It updates the local paper portfolio only.

## Dashboard

```bash
uv run python main.py serve
```

Open the local address printed by Uvicorn, normally `http://127.0.0.1:8421`.

The dashboard lets you:

- see cash, equity, and paper positions
- submit a structured market snapshot for committee review
- inspect each specialist report
- inspect the risk officer and deterministic risk decision
- approve or reject paper proposals
- view the agent scorecard and recent runs

## Agent grading

After enough time has passed to judge a committee run, record the realized return for the chosen evaluation window:

```bash
uv run python main.py evaluate 7 --realized-return-pct 6.4
uv run python main.py metrics
```

The current scorecard records direction accuracy and a confidence-weighted score. It is deliberately simple so the scoring methodology can evolve without contaminating the trading logic.

## Batch / automation entrypoint

`scripts/run_watchlist.py` is designed for an external scheduler. It creates proposals but **never approves them**.

```bash
uv run python scripts/run_watchlist.py data/watchlist.example.json
```

A future market-data connector can generate the JSON snapshots before this command runs. This separation keeps price ingestion deterministic and auditable.

## Optional structured market-data adapter

`investment_agents.market_data.PolygonMarketDataProvider` is included as a small adapter for a separately configured `POLYGON_API_KEY`. It currently provides a latest structured price only. The app does not require Polygon because you can supply snapshots manually or from another data pipeline.

## Local tests and eval harness

```bash
uv run pytest
uv run python evals/run_local.py
```

The deterministic suite tests the most important safety invariants: caps, cash reserve, risk vetoes, no shorting, and explicit human approval.

## Files that matter

```text
investment_agents/
  agents.py          OpenAI Agents SDK definitions
  orchestrator.py    parallel committee workflow
  prompts.py         specialist and manager instructions
  risk_engine.py     deterministic portfolio/risk constraints
  broker.py          paper broker + live-broker hard stop
  database.py        SQLite audit trail and scorecard
  webapp.py          local review dashboard
  market_data.py     optional structured market-data adapter
main.py              CLI and local server entrypoint
scripts/run_watchlist.py
                     schedule-friendly batch entrypoint
tests/               deterministic safety tests
evals/               local eval harness
AGENTS.md             Codex maintenance rules for this repository
```

## Recommended next production steps

1. Connect a licensed/appropriate market-data source for prices, history, fundamentals, and corporate actions.
2. Add automatic outcome evaluation using historical price data and fixed horizons.
3. Build portfolio-level exposure controls: sector, factor, beta, correlation, drawdown, and liquidity.
4. Add a backtest/replay harness before changing any sizing rule.
5. Add authentication if the dashboard ever leaves localhost.
6. Keep brokerage execution paper-only until the system has accumulated a meaningful audited track record and every order path has separate controls, idempotency, limits, and human authorization.

