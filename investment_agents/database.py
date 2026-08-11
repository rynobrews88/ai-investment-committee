from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .models import AnalystReport, MarketSnapshot, PaperOrder, PortfolioSnapshot, Position, RiskDecision, RiskReview, TradeProposal, utc_now_iso


SCHEMA = """
CREATE TABLE IF NOT EXISTS portfolio_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    cash REAL NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS positions (
    ticker TEXT PRIMARY KEY,
    shares REAL NOT NULL,
    avg_cost REAL NOT NULL,
    last_price REAL NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS committee_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    status TEXT NOT NULL,
    market_snapshot_json TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS analyst_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    agent_name TEXT NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(run_id) REFERENCES committee_runs(id)
);

CREATE TABLE IF NOT EXISTS risk_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    review_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(run_id) REFERENCES committee_runs(id)
);

CREATE TABLE IF NOT EXISTS proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    ticker TEXT NOT NULL,
    proposal_json TEXT NOT NULL,
    risk_decision_json TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    approved_at TEXT,
    FOREIGN KEY(run_id) REFERENCES committee_runs(id)
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL,
    order_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(proposal_id) REFERENCES proposals(id)
);

CREATE TABLE IF NOT EXISTS report_outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL UNIQUE,
    realized_return_pct REAL NOT NULL,
    direction_correct INTEGER NOT NULL,
    weighted_score REAL NOT NULL,
    evaluated_at TEXT NOT NULL,
    FOREIGN KEY(report_id) REFERENCES analyst_reports(id)
);
"""


class Database:
    def __init__(self, path: Path, starting_cash: float = 100000.0):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.starting_cash = starting_cash
        self.initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connection() as conn:
            conn.executescript(SCHEMA)
            conn.execute(
                "INSERT OR IGNORE INTO portfolio_state(id, cash, updated_at) VALUES (1, ?, ?)",
                (self.starting_cash, utc_now_iso()),
            )

    def portfolio_snapshot(self) -> PortfolioSnapshot:
        with self.connection() as conn:
            cash = float(conn.execute("SELECT cash FROM portfolio_state WHERE id = 1").fetchone()["cash"])
            rows = conn.execute("SELECT ticker, shares, avg_cost, last_price FROM positions ORDER BY ticker").fetchall()
        return PortfolioSnapshot(cash=cash, positions=[Position(**dict(row)) for row in rows])

    def mark_price(self, ticker: str, price: float) -> None:
        with self.connection() as conn:
            conn.execute(
                "UPDATE positions SET last_price = ?, updated_at = ? WHERE ticker = ?",
                (price, utc_now_iso(), ticker.upper()),
            )

    def create_run(self, market: MarketSnapshot) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                "INSERT INTO committee_runs(ticker, status, market_snapshot_json, started_at) VALUES (?, 'RUNNING', ?, ?)",
                (market.ticker.upper(), market.model_dump_json(), utc_now_iso()),
            )
            return int(cur.lastrowid)

    def complete_run(self, run_id: int, status: str = "COMPLETE") -> None:
        with self.connection() as conn:
            conn.execute(
                "UPDATE committee_runs SET status = ?, completed_at = ? WHERE id = ?",
                (status, utc_now_iso(), run_id),
            )

    def save_report(self, run_id: int, report: AnalystReport) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                "INSERT INTO analyst_reports(run_id, agent_name, report_json, created_at) VALUES (?, ?, ?, ?)",
                (run_id, report.agent_name, report.model_dump_json(), utc_now_iso()),
            )
            return int(cur.lastrowid)

    def save_risk_review(self, run_id: int, review: RiskReview) -> int:
        with self.connection() as conn:
            cur = conn.execute(
                "INSERT INTO risk_reviews(run_id, review_json, created_at) VALUES (?, ?, ?)",
                (run_id, review.model_dump_json(), utc_now_iso()),
            )
            return int(cur.lastrowid)

    def save_proposal(self, run_id: int, proposal: TradeProposal, decision: RiskDecision) -> int:
        status = "PENDING_APPROVAL" if decision.approved and decision.action.value != "HOLD" else "BLOCKED_OR_HOLD"
        with self.connection() as conn:
            cur = conn.execute(
                """INSERT INTO proposals(run_id, ticker, proposal_json, risk_decision_json, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    run_id,
                    proposal.ticker,
                    proposal.model_dump_json(),
                    decision.model_dump_json(),
                    status,
                    utc_now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def get_proposal(self, proposal_id: int) -> tuple[TradeProposal, RiskDecision, str]:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT proposal_json, risk_decision_json, status FROM proposals WHERE id = ?",
                (proposal_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"proposal {proposal_id} not found")
        return (
            TradeProposal.model_validate_json(row["proposal_json"]),
            RiskDecision.model_validate_json(row["risk_decision_json"]),
            str(row["status"]),
        )

    def pending_proposals(self) -> list[dict]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT id, ticker, proposal_json, risk_decision_json, created_at FROM proposals WHERE status = 'PENDING_APPROVAL' ORDER BY id DESC"
            ).fetchall()
        result = []
        for row in rows:
            result.append(
                {
                    "id": row["id"],
                    "ticker": row["ticker"],
                    "proposal": json.loads(row["proposal_json"]),
                    "risk_decision": json.loads(row["risk_decision_json"]),
                    "created_at": row["created_at"],
                }
            )
        return result

    def execute_paper_order(self, order: PaperOrder) -> None:
        with self.connection() as conn:
            proposal_row = conn.execute(
                "SELECT status FROM proposals WHERE id = ?", (order.proposal_id,)
            ).fetchone()
            if proposal_row is None:
                raise KeyError(f"proposal {order.proposal_id} not found")
            if proposal_row["status"] != "PENDING_APPROVAL":
                raise ValueError(f"proposal is not pending approval: {proposal_row['status']}")

            # Atomically claim the proposal so concurrent approval attempts cannot
            # create duplicate paper orders. Any later error rolls this transaction back.
            claim = conn.execute(
                "UPDATE proposals SET status = 'EXECUTING' WHERE id = ? AND status = 'PENDING_APPROVAL'",
                (order.proposal_id,),
            )
            if claim.rowcount != 1:
                raise ValueError("proposal was already claimed or is no longer pending")

            cash = float(conn.execute("SELECT cash FROM portfolio_state WHERE id = 1").fetchone()["cash"])
            pos_row = conn.execute(
                "SELECT ticker, shares, avg_cost, last_price FROM positions WHERE ticker = ?",
                (order.ticker.upper(),),
            ).fetchone()

            if order.side == "BUY":
                if order.notional > cash + 1e-9:
                    raise ValueError("insufficient paper cash")
                old_shares = float(pos_row["shares"]) if pos_row else 0.0
                old_avg = float(pos_row["avg_cost"]) if pos_row else 0.0
                new_shares = old_shares + order.shares
                new_avg = ((old_shares * old_avg) + order.notional) / new_shares
                new_cash = cash - order.notional
            else:
                if pos_row is None or float(pos_row["shares"]) + 1e-9 < order.shares:
                    raise ValueError("insufficient paper shares")
                old_shares = float(pos_row["shares"])
                new_shares = old_shares - order.shares
                new_avg = float(pos_row["avg_cost"]) if new_shares > 0 else 0.0
                new_cash = cash + order.notional

            conn.execute(
                "UPDATE portfolio_state SET cash = ?, updated_at = ? WHERE id = 1",
                (new_cash, utc_now_iso()),
            )
            if new_shares <= 1e-9:
                conn.execute("DELETE FROM positions WHERE ticker = ?", (order.ticker.upper(),))
            else:
                conn.execute(
                    """INSERT INTO positions(ticker, shares, avg_cost, last_price, updated_at)
                       VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(ticker) DO UPDATE SET
                         shares=excluded.shares,
                         avg_cost=excluded.avg_cost,
                         last_price=excluded.last_price,
                         updated_at=excluded.updated_at""",
                    (order.ticker.upper(), new_shares, new_avg, order.fill_price, utc_now_iso()),
                )

            conn.execute(
                "INSERT INTO orders(proposal_id, order_json, created_at) VALUES (?, ?, ?)",
                (order.proposal_id, order.model_dump_json(), utc_now_iso()),
            )
            conn.execute(
                "UPDATE proposals SET status = 'PAPER_FILLED', approved_at = ? WHERE id = ?",
                (utc_now_iso(), order.proposal_id),
            )

    def reject_proposal(self, proposal_id: int) -> None:
        with self.connection() as conn:
            cur = conn.execute(
                "UPDATE proposals SET status = 'REJECTED' WHERE id = ? AND status = 'PENDING_APPROVAL'",
                (proposal_id,),
            )
            if cur.rowcount == 0:
                raise ValueError("proposal was not pending approval")

    def recent_runs(self, limit: int = 20) -> list[dict]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT id, ticker, status, started_at, completed_at FROM committee_runs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def evaluate_run(self, run_id: int, realized_return_pct: float) -> int:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT id, report_json FROM analyst_reports WHERE run_id = ?", (run_id,)
            ).fetchall()
            count = 0
            for row in rows:
                report = AnalystReport.model_validate_json(row["report_json"])
                if report.stance.value == "bullish":
                    correct = realized_return_pct > 0
                    directional = realized_return_pct
                elif report.stance.value == "bearish":
                    correct = realized_return_pct < 0
                    directional = -realized_return_pct
                else:
                    correct = abs(realized_return_pct) < 2.0
                    directional = max(0.0, 2.0 - abs(realized_return_pct))
                weighted_score = directional * report.confidence
                conn.execute(
                    """INSERT INTO report_outcomes(report_id, realized_return_pct, direction_correct, weighted_score, evaluated_at)
                       VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(report_id) DO UPDATE SET
                         realized_return_pct=excluded.realized_return_pct,
                         direction_correct=excluded.direction_correct,
                         weighted_score=excluded.weighted_score,
                         evaluated_at=excluded.evaluated_at""",
                    (row["id"], realized_return_pct, int(correct), weighted_score, utc_now_iso()),
                )
                count += 1
            return count

    def agent_metrics(self) -> list[dict]:
        with self.connection() as conn:
            rows = conn.execute(
                """SELECT ar.agent_name,
                          COUNT(ro.id) AS evaluated_reports,
                          AVG(ro.direction_correct) AS hit_rate,
                          AVG(ro.weighted_score) AS avg_weighted_score
                   FROM analyst_reports ar
                   LEFT JOIN report_outcomes ro ON ro.report_id = ar.id
                   GROUP BY ar.agent_name
                   ORDER BY ar.agent_name"""
            ).fetchall()
        result = []
        for row in rows:
            result.append(
                {
                    "agent_name": row["agent_name"],
                    "evaluated_reports": int(row["evaluated_reports"]),
                    "hit_rate": None if row["hit_rate"] is None else float(row["hit_rate"]),
                    "avg_weighted_score": None if row["avg_weighted_score"] is None else float(row["avg_weighted_score"]),
                }
            )
        return result
