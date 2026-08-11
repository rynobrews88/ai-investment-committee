# Project status

## Implemented
- Multi-agent committee: fundamental, macro, news/catalyst, quantitative, qualitative risk, portfolio manager.
- OpenAI Agents SDK structured outputs.
- Parallel specialist execution.
- Web research for fundamental/macro/news agents.
- Prompt-injection-resistant source handling instructions.
- Deterministic portfolio risk engine.
- Confidence/risk-adjusted position sizing where lower risk may earn more size but hard caps always win.
- 8% single-name cap, 4% max trade, 10% cash reserve, no shorting, minimum confidence gate, extreme-volatility gate.
- Risk-reducing sells are not blocked merely because volatility is high.
- Human approval gate.
- Paper broker only; no live broker implementation.
- Revalidation against stale/high paper fill prices.
- Atomic proposal claiming to reduce duplicate-fill risk.
- SQLite audit trail.
- Local dashboard.
- CLI.
- Schedule-friendly batch entrypoint.
- Optional structured market-data adapter.
- Agent outcome scoring / hit-rate tracking.
- Codex `AGENTS.md` maintenance policy.
- 11 deterministic tests and local eval harness.

## Validation completed here
- Python compilation: PASS.
- Deterministic test suite: 11 PASS.
- Local eval harness: PASS.

## Environment blocker in this ChatGPT sandbox
This sandbox cannot reach PyPI, so it could not install `openai-agents==0.18.3` and therefore could not perform a live OpenAI model call. The code targets the current OpenAI Agents SDK APIs documented for Agent, Runner, structured `output_type`, WebSearchTool, and tracing.

## First run on a normal PC
1. Extract the project.
2. Open PowerShell in the project folder.
3. Run `powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1`.
4. Put the saved API key in `.env.local` as `OPENAI_API_KEY=...`.
5. Run `.venv\Scripts\python.exe main.py serve`.
6. Open `http://127.0.0.1:8421`.

Keep the system in paper mode while collecting and evaluating its track record.


## v0.1.2 Windows setup fix
- Setup now validates a real Python 3.11+ interpreter instead of trusting the Windows App Execution Alias.
- Prefers `py -3` on Windows.
- Removes incomplete `.venv` directories and recreates them safely.
- Stops immediately if virtual-environment creation fails.
