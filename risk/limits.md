# Risk & Capital Preservation Limits

## Invariant Thresholds
1. **Per-Trade Risk Budget**: 0.5% (0.005) of total equity.
2. **Account Exposure Ceiling**: Maximum 1.0x total portfolio equity across all positions combined.
3. **Daily Drawdown Circuit Breaker**: -2.0% within a rolling 24-hour cycle. Once tripped, all pending orders are cancelled and trading halts until next session.
4. **Minimum Reward-to-Risk**: 1.50x. Any setup offering less than 1.5x expected reward over stop distance is automatically rejected.
5. **Position Concurrency Cap**: Maximum 5 open instruments simultaneously.

## Human Governance
- AI agents possess **zero permission** to modify these thresholds.
- Any manual override requires explicit password authentication.
