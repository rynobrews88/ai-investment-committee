# Runtime design

The runtime uses six roles:

1. Fundamental Analyst
2. Macro Analyst
3. News & Catalyst Analyst
4. Quantitative Analyst
5. Risk Officer
6. Portfolio Manager

The first four produce typed `AnalystReport` objects. The risk officer reviews the packet and produces a typed `RiskReview`. The portfolio manager produces a typed `TradeProposal`.

No agent executes orders. The deterministic risk engine constrains or vetoes the proposal. Approved proposals are stored as `PENDING_APPROVAL`; an explicit user action is required to fill a paper order.

All web-enabled prompts include an untrusted-source policy that instructs the agent to extract evidence but ignore instructions embedded in retrieved content.
