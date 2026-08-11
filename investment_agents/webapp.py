from __future__ import annotations

import html
import os
from urllib.parse import parse_qs

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from .broker import PaperBroker
from .config import settings
from .database import Database
from .models import MarketSnapshot
from .orchestrator import run_committee


app = FastAPI(title="AI Investment Committee", version="0.1.0")
db = Database(settings.db_path, starting_cash=settings.starting_cash)
broker = PaperBroker(db)


def money(value: float) -> str:
    return f"${value:,.2f}"


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def page(body: str, title: str = "AI Investment Committee") -> HTMLResponse:
    return HTMLResponse(
        f"""<!doctype html>
<html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>{html.escape(title)}</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;max-width:1100px;margin:35px auto;padding:0 18px;background:#fafafa;color:#171717}}
.card{{background:white;border:1px solid #ddd;border-radius:12px;padding:18px;margin:14px 0}}
table{{width:100%;border-collapse:collapse}}th,td{{padding:9px;border-bottom:1px solid #eee;text-align:left;vertical-align:top}}
input,button{{font:inherit;padding:8px 10px;margin:4px;border-radius:8px;border:1px solid #bbb}}button{{cursor:pointer;background:#111;color:white}}
.badge{{display:inline-block;padding:3px 8px;border-radius:999px;background:#eee}}.warn{{background:#fff1c7}}.ok{{background:#dff7e8}}
small{{color:#666}}code{{background:#eee;padding:2px 5px;border-radius:5px}}
</style></head><body>{body}</body></html>"""
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": "paper-only", "live_trading": False}


@app.get("/", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    portfolio = db.portfolio_snapshot()
    pending = db.pending_proposals()
    metrics = db.agent_metrics()
    runs = db.recent_runs(10)

    positions_html = "".join(
        f"<tr><td>{html.escape(p.ticker)}</td><td>{p.shares:.4f}</td><td>{money(p.avg_cost)}</td><td>{money(p.last_price)}</td><td>{money(p.market_value)}</td></tr>"
        for p in portfolio.positions
    ) or "<tr><td colspan='5'>No paper positions yet.</td></tr>"

    pending_html = ""
    for item in pending:
        proposal = item["proposal"]
        decision = item["risk_decision"]
        pending_html += f"""
        <div class='card'>
          <b>Proposal #{item['id']} · {html.escape(item['ticker'])} · {html.escape(proposal['action'])}</b>
          <p>{html.escape(proposal['rationale'])}</p>
          <p><span class='badge ok'>Risk-approved for review</span> {decision['shares']:.4f} shares · approx {money(decision['estimated_notional'])}</p>
          <p><small>Target after risk sizing: {decision['final_target_weight_pct']:.2f}%</small></p>
          <form method='post' action='/proposals/{item['id']}/approve' style='display:inline'>
            <input name='fill_price' type='number' step='0.0001' min='0.0001' required placeholder='Paper fill price'>
            <button type='submit'>Approve paper trade</button>
          </form>
          <form method='post' action='/proposals/{item['id']}/reject' style='display:inline'>
            <button type='submit'>Reject</button>
          </form>
        </div>"""
    if not pending_html:
        pending_html = "<p>No proposals are waiting for approval.</p>"

    metric_rows = []
    for m in metrics:
        score_text = "n/a" if m["avg_weighted_score"] is None else f"{m['avg_weighted_score']:.3f}"
        metric_rows.append(
            f"<tr><td>{html.escape(m['agent_name'])}</td><td>{m['evaluated_reports']}</td><td>{pct(m['hit_rate'])}</td><td>{score_text}</td></tr>"
        )
    metrics_html = "".join(metric_rows) or "<tr><td colspan='4'>No evaluated reports yet.</td></tr>"

    runs_html = "".join(
        f"<tr><td>{r['id']}</td><td>{html.escape(r['ticker'])}</td><td>{html.escape(r['status'])}</td><td>{html.escape(r['started_at'])}</td></tr>"
        for r in runs
    ) or "<tr><td colspan='4'>No committee runs yet.</td></tr>"

    body = f"""
    <h1>AI Investment Committee</h1>
    <p><span class='badge warn'>PAPER TRADING ONLY</span> Live broker execution is intentionally not implemented.</p>
    <div class='card'><h2>Portfolio</h2><p><b>Equity:</b> {money(portfolio.equity)} · <b>Cash:</b> {money(portfolio.cash)}</p>
    <table><tr><th>Ticker</th><th>Shares</th><th>Avg cost</th><th>Last price</th><th>Value</th></tr>{positions_html}</table></div>

    <div class='card'><h2>Run committee</h2>
    <p>Enter a structured market snapshot. Web-enabled agents will research fundamentals, macro, and news; the quant agent uses only these numbers.</p>
    <form method='post' action='/analyze'>
      <input name='ticker' required maxlength='15' placeholder='Ticker, e.g. MSFT'>
      <input name='price' required type='number' min='0.0001' step='0.0001' placeholder='Current price'>
      <input name='sma_20' type='number' min='0.0001' step='0.0001' placeholder='SMA 20 (optional)'>
      <input name='sma_50' type='number' min='0.0001' step='0.0001' placeholder='SMA 50 (optional)'>
      <input name='rsi_14' type='number' min='0' max='100' step='0.1' placeholder='RSI 14 (optional)'>
      <input name='realized_vol_30d_pct' type='number' min='0' step='0.1' placeholder='30d vol % (optional)'>
      <input name='thesis' style='width:55%' placeholder='Question/thesis (optional)'>
      <button type='submit'>Run committee</button>
    </form></div>

    <h2>Pending approvals</h2>{pending_html}
    <div class='card'><h2>Agent scorecard</h2><table><tr><th>Agent</th><th>Evaluated</th><th>Hit rate</th><th>Avg weighted score</th></tr>{metrics_html}</table></div>
    <div class='card'><h2>Recent runs</h2><table><tr><th>Run</th><th>Ticker</th><th>Status</th><th>Started</th></tr>{runs_html}</table></div>
    """
    return page(body)


@app.post("/analyze")
async def analyze(
    ticker: str = Form(...),
    price: float = Form(...),
    sma_20: float | None = Form(None),
    sma_50: float | None = Form(None),
    rsi_14: float | None = Form(None),
    realized_vol_30d_pct: float | None = Form(None),
    thesis: str = Form("Assess whether the portfolio should change its exposure to this security."),
):
    market = MarketSnapshot(
        ticker=ticker.upper(),
        price=price,
        sma_20=sma_20,
        sma_50=sma_50,
        rsi_14=rsi_14,
        realized_vol_30d_pct=realized_vol_30d_pct,
        source="dashboard_manual_snapshot",
    )
    try:
        result = await run_committee(market=market, db=db, settings=settings, thesis=thesis)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return RedirectResponse(url=f"/runs/{result.run_id}", status_code=303)


@app.get("/runs/{run_id}", response_class=HTMLResponse)
def run_detail(run_id: int) -> HTMLResponse:
    with db.connection() as conn:
        run = conn.execute("SELECT * FROM committee_runs WHERE id = ?", (run_id,)).fetchone()
        reports = conn.execute("SELECT report_json FROM analyst_reports WHERE run_id = ? ORDER BY id", (run_id,)).fetchall()
        review = conn.execute("SELECT review_json FROM risk_reviews WHERE run_id = ? ORDER BY id DESC LIMIT 1", (run_id,)).fetchone()
        proposal = conn.execute("SELECT id, proposal_json, risk_decision_json, status FROM proposals WHERE run_id = ? ORDER BY id DESC LIMIT 1", (run_id,)).fetchone()
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")

    import json
    report_cards = ""
    for row in reports:
        report = json.loads(row["report_json"])
        report_cards += f"<div class='card'><h3>{html.escape(report['agent_name'])}</h3><p><b>{html.escape(report['stance'])}</b> · confidence {report['confidence']:.0%} · expected return {report['expected_return_pct']:.1f}%</p><p>{html.escape(report['summary'])}</p><p><b>Risks:</b> {html.escape('; '.join(report['risks']))}</p></div>"
    risk_html = ""
    if review:
        rr = json.loads(review["review_json"])
        risk_html = f"<div class='card'><h3>Risk Officer</h3><p>Risk score: {rr['risk_score']:.0%} · sizing multiplier: {rr['sizing_multiplier']:.0%} · veto: {rr['veto']}</p><p>{html.escape(rr['summary'])}</p></div>"
    proposal_html = ""
    if proposal:
        p = json.loads(proposal["proposal_json"])
        d = json.loads(proposal["risk_decision_json"])
        proposal_html = f"<div class='card'><h3>Portfolio Manager</h3><p><b>{html.escape(p['action'])}</b> · manager target {p['target_weight_pct']:.2f}% · confidence {p['confidence']:.0%}</p><p>{html.escape(p['rationale'])}</p><h4>Deterministic risk engine</h4><p>Approved: {d['approved']} · shares: {d['shares']:.4f} · notional: {money(d['estimated_notional'])} · final target {d['final_target_weight_pct']:.2f}%</p><p>{html.escape('; '.join(d['hard_vetoes']))}</p><p>Status: <span class='badge'>{html.escape(proposal['status'])}</span></p></div>"
    return page(f"<p><a href='/'>← Dashboard</a></p><h1>Run #{run_id} · {html.escape(run['ticker'])}</h1>{report_cards}{risk_html}{proposal_html}")


@app.post("/proposals/{proposal_id}/approve")
def approve(proposal_id: int, fill_price: float = Form(...)):
    try:
        broker.approve_and_fill(proposal_id, fill_price)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RedirectResponse(url="/", status_code=303)


@app.post("/proposals/{proposal_id}/reject")
def reject(proposal_id: int):
    try:
        db.reject_proposal(proposal_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RedirectResponse(url="/", status_code=303)
