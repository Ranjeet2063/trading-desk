"""
risk/engine.py: Deterministic Risk Management Engine.
STRICT HUMAN CODE ONLY - NO AI MAY MODIFY THIS FILE.
Enforces non-negotiable capital preservation invariants before any order execution.
"""
from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class Proposal:
    symbol: str
    side: str        # "buy" or "sell"
    entry: float
    stop: float
    target: float


# Immutable capital protection parameters
RISK_PER_TRADE: float = 0.005   # Lose max 0.5% of total equity if stop loss hits
MAX_EXPOSURE: float = 1.0       # All open positions combined <= 1.0x account equity
MAX_DAILY_LOSS: float = 0.02    # Down 2% in 24 hours = Halt all new trades
MAX_POSITIONS: int = 5          # Maximum 5 simultaneous open positions
MIN_REWARD_RATIO: float = 1.5   # Target reward must be at least 1.5x of stop risk


def check_proposal(
    p: Proposal,
    equity: float,
    current_exposure: float,
    open_positions: int,
    pnl_today: float
) -> Tuple[float, str]:
    """
    Rigorously verifies a trade proposal against capital preservation invariants.
    Returns: (quantity, status_string)
    """
    if equity <= 0:
        return 0.0, "REJECT: Equity is zero or negative"

    # Invariant 1: Circuit breaker daily drawdown limit
    if pnl_today <= -MAX_DAILY_LOSS * equity:
        return 0.0, f"REJECT: Daily loss limit hit ({pnl_today:.2f} <= {-MAX_DAILY_LOSS * equity:.2f})"

    # Invariant 2: Maximum concurrent positions limit
    if open_positions >= MAX_POSITIONS:
        return 0.0, f"REJECT: Maximum position cap reached ({open_positions}/{MAX_POSITIONS})"

    # Invariant 3: Valid direction and stop/target placement
    long_valid = p.side.lower() == "buy" and (p.stop < p.entry < p.target)
    short_valid = p.side.lower() == "sell" and (p.target < p.entry < p.stop)
    if not (long_valid or short_valid):
        return 0.0, "REJECT: Invalid stop/target orientation for order side"

    # Invariant 4: Risk to Reward ratio
    risk_per_unit = abs(p.entry - p.stop)
    reward_per_unit = abs(p.target - p.entry)
    if risk_per_unit <= 0:
        return 0.0, "REJECT: Stop distance cannot be zero"

    reward_ratio = reward_per_unit / risk_per_unit
    if reward_ratio < MIN_REWARD_RATIO:
        return 0.0, f"REJECT: Reward/risk ratio {reward_ratio:.2f} is under required {MIN_REWARD_RATIO}x"

    # Invariant 5: Exposure headroom
    available_room = (MAX_EXPOSURE * equity) - current_exposure
    if available_room <= 0:
        return 0.0, "REJECT: Zero exposure room remaining"

    # Invariant 6: Exact position sizing by risk budget
    # Sizing = (Equity * RISK_PER_TRADE) / risk_per_unit
    max_risk_dollars = equity * RISK_PER_TRADE
    target_qty_by_risk = max_risk_dollars / risk_per_unit

    # Bound by exposure headroom
    max_qty_by_exposure = available_room / p.entry
    final_qty = min(target_qty_by_risk, max_qty_by_exposure)

    if final_qty <= 0:
        return 0.0, "REJECT: Calculated quantity is zero or negligible"

    return round(final_qty, 6), f"APPROVED (Qty: {final_qty:.6f}, Risk: ${final_qty * risk_per_unit:.2f})"
