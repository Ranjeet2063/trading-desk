"""
execution/paper_trader.py: High-Fidelity Paper Trading Node.
Executes live market forward simulations and optional Bybit Testnet synchronization.
Enforces that every order strictly passes risk/engine.py before any position is recorded.
"""
import os
import sys
import json
import time
import datetime
import ccxt
import pandas as pd
from typing import Dict, Any, Optional

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from risk.engine import Proposal, check_proposal
from strategies.ramanujan_invariant.strategy import generate_signals

STATE_FILE = os.path.join(PROJECT_ROOT, "reports/paper_state.json")
DEFAULT_INITIAL_EQUITY = 10000.0
FEE_BPS_PER_SIDE = 10.0  # 10 bps per side friction


class PaperAccount:
    def __init__(self, state_file: str = STATE_FILE):
        self.state_file = state_file
        self.state: Dict[str, Any] = self._load_or_init()

    def _load_or_init(self) -> Dict[str, Any]:
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        now_date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        initial_state = {
            "initial_equity": DEFAULT_INITIAL_EQUITY,
            "cash": DEFAULT_INITIAL_EQUITY,
            "equity": DEFAULT_INITIAL_EQUITY,
            "positions": {},
            "trade_history": [],
            "daily_pnl": 0.0,
            "pnl_date": now_date,
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat()
        }
        self._save(initial_state)
        return initial_state

    def _save(self, state: Optional[Dict[str, Any]] = None):
        if state is not None:
            self.state = state
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        with open(self.state_file, "w") as f:
            json.dump(self.state, f, indent=2)

    def check_daily_reset(self):
        today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        if self.state.get("pnl_date") != today:
            self.state["pnl_date"] = today
            self.state["daily_pnl"] = 0.0
            self._save()

    def get_summary(self) -> Dict[str, Any]:
        pos_count = len(self.state["positions"])
        trades = self.state["trade_history"]
        wins = [t for t in trades if t["net_pnl"] > 0]
        win_rate = (len(wins) / len(trades) * 100.0) if trades else 0.0
        total_pnl = sum(t["net_pnl"] for t in trades)
        return {
            "cash": self.state["cash"],
            "equity": self.state["equity"],
            "open_positions": pos_count,
            "total_trades": len(trades),
            "win_rate": round(win_rate, 2),
            "total_realized_pnl": round(total_pnl, 2),
            "daily_pnl": round(self.state["daily_pnl"], 2)
        }


def run_paper_tick(
    symbol: str = "BTC/USDT",
    timeframe: str = "4h",
    exchange_name: str = "binance"
) -> Dict[str, Any]:
    """
    Executes a single market check tick:
    1. Fetches recent candles from exchange public API
    2. Runs strategy signal engine
    3. Manages trailing stops and open positions
    4. Evaluates new proposals through risk/engine.py
    """
    account = PaperAccount()
    account.check_daily_reset()

    # Public exchange client (no secrets required for market data)
    ex = getattr(ccxt, exchange_name)({"enableRateLimit": True})
    print(f"[*] Fetching market telemetry for {symbol} ({timeframe}) from {exchange_name.upper()}...")
    raw_candles = ex.fetch_ohlcv(symbol, timeframe, limit=120)

    df = pd.DataFrame(raw_candles, columns=["time", "open", "high", "low", "close", "volume"])
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    df = df.set_index("time").sort_index()

    # Generate signals
    df_sig = generate_signals(df)
    latest_bar = df_sig.iloc[-1]
    prev_bar = df_sig.iloc[-2]

    curr_price = float(latest_bar["close"])
    curr_atr = float(latest_bar["atr"]) if not pd.isna(latest_bar["atr"]) else curr_price * 0.02
    target_signal = int(latest_bar["signal"])

    pos_dict = account.state["positions"]
    open_pos = pos_dict.get(symbol)
    fee_rate = FEE_BPS_PER_SIDE / 10000.0

    action_taken = "NO_ACTION"

    # 1. Manage Active Position
    if open_pos is not None:
        side = open_pos["side"]
        entry = open_pos["entry"]
        qty = open_pos["qty"]
        stop = open_pos["stop"]
        target = open_pos["target"]

        # Update Trailing Stop
        if side == "buy":
            open_pos["highest"] = max(open_pos.get("highest", entry), curr_price)
            new_stop = open_pos["highest"] - (2.5 * curr_atr)
            if new_stop > stop:
                open_pos["stop"] = round(new_stop, 2)
                print(f"  [TRAILING STOP] Raised to ${open_pos['stop']}")
        elif side == "sell":
            open_pos["lowest"] = min(open_pos.get("lowest", entry), curr_price)
            new_stop = open_pos["lowest"] + (2.5 * curr_atr)
            if new_stop < stop:
                open_pos["stop"] = round(new_stop, 2)
                print(f"  [TRAILING STOP] Lowered to ${open_pos['stop']}")

        # Check Exits
        exit_triggered = False
        exit_reason = ""
        if side == "buy":
            if curr_price <= open_pos["stop"]:
                exit_triggered = True
                exit_reason = "STOP_LOSS_HIT"
            elif curr_price >= target:
                exit_triggered = True
                exit_reason = "TAKE_PROFIT_HIT"
            elif target_signal == -1:
                exit_triggered = True
                exit_reason = "SIGNAL_REVERSED"
        elif side == "sell":
            if curr_price >= open_pos["stop"]:
                exit_triggered = True
                exit_reason = "STOP_LOSS_HIT"
            elif curr_price <= target:
                exit_triggered = True
                exit_reason = "TAKE_PROFIT_HIT"
            elif target_signal == 1:
                exit_triggered = True
                exit_reason = "SIGNAL_REVERSED"

        if exit_triggered:
            gross_pnl = (curr_price - entry) * qty if side == "buy" else (entry - curr_price) * qty
            fee = (entry * qty * fee_rate) + (curr_price * qty * fee_rate)
            net_pnl = gross_pnl - fee

            account.state["cash"] += (entry * qty if side == "buy" else 0.0) + net_pnl
            account.state["equity"] += net_pnl
            account.state["daily_pnl"] += net_pnl

            trade_record = {
                "symbol": symbol,
                "side": side,
                "entry": entry,
                "exit": curr_price,
                "qty": qty,
                "net_pnl": round(net_pnl, 2),
                "fee": round(fee, 2),
                "reason": exit_reason,
                "entry_time": open_pos["timestamp"],
                "exit_time": datetime.datetime.now(datetime.timezone.utc).isoformat()
            }
            account.state["trade_history"].append(trade_record)
            del account.state["positions"][symbol]
            account._save()
            print(f"  [EXIT EXECUTED] {exit_reason} | Net PnL: ${net_pnl:.2f}")
            action_taken = f"CLOSED_{exit_reason}"

    # 2. Evaluate New Entry if Flat
    if symbol not in account.state["positions"] and target_signal != 0:
        side = "buy" if target_signal == 1 else "sell"
        # Minimum 1.66x reward-to-risk ratio
        stop_dist = 2.0 * curr_atr
        target_dist = 3.5 * curr_atr

        stop_price = round(curr_price - stop_dist, 2) if side == "buy" else round(curr_price + stop_dist, 2)
        target_price = round(curr_price + target_dist, 2) if side == "buy" else round(curr_price - target_dist, 2)

        proposal = Proposal(
            symbol=symbol,
            side=side,
            entry=curr_price,
            stop=stop_price,
            target=target_price
        )

        current_exposure = sum(p["entry"] * p["qty"] for p in account.state["positions"].values())
        open_count = len(account.state["positions"])

        qty, status = check_proposal(
            proposal,
            equity=account.state["equity"],
            current_exposure=current_exposure,
            open_positions=open_count,
            pnl_today=account.state["daily_pnl"]
        )

        print(f"[*] Trade Proposal Evaluated: {side.upper()} {symbol} @ ${curr_price:.2f}")
        print(f"    Risk Engine Verdict: {status}")

        if status.startswith("APPROVED") and qty > 0:
            order_cost = curr_price * qty
            account.state["positions"][symbol] = {
                "side": side,
                "entry": curr_price,
                "qty": qty,
                "stop": stop_price,
                "target": target_price,
                "highest": curr_price,
                "lowest": curr_price,
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
            }
            account.state["cash"] -= order_cost if side == "buy" else 0.0
            account._save()
            action_taken = f"OPENED_{side.upper()}"
            print(f"  [PAPER ORDER FILLED] {side.upper()} {qty} {symbol} @ ${curr_price:.2f}")
        else:
            action_taken = f"REJECTED: {status}"

    # Recalculate Mark-to-Market Equity (symbol-isolated)
    total_positions_value = 0.0
    for s, p in account.state["positions"].items():
        if s == symbol:
            p["current_price"] = curr_price
        mark = p.get("current_price", p["entry"])
        if p["side"] == "buy":
            total_positions_value += mark * p["qty"]
        else:
            unrealized = (p["entry"] - mark) * p["qty"]
            total_positions_value += (p["entry"] * p["qty"]) + unrealized

    account.state["equity"] = round(account.state["cash"] + total_positions_value, 2)
    account._save()

    summary = account.get_summary()
    summary["current_price"] = curr_price
    summary["action"] = action_taken
    return summary


def display_paper_hud():
    account = PaperAccount()
    s = account.get_summary()
    print("\n" + "=" * 65)
    print("         24/7 QUANT DESK: PAPER TRADING HUD")
    print("=" * 65)
    print(f"Account Equity:       ${s['equity']:,.2f}")
    print(f"Uncommitted Cash:     ${s['cash']:,.2f}")
    print(f"Today PnL (24h):      ${s['daily_pnl']:,.2f}")
    print("-" * 65)
    print(f"Total Closed Trades:  {s['total_trades']}")
    print(f"Overall Win Rate:     {s['win_rate']}%")
    print(f"Realized PnL:         ${s['total_realized_pnl']:,.2f}")
    print("-" * 65)
    print(f"Active Positions:     {s['open_positions']}")

    for sym, p in account.state["positions"].items():
        print(f"  -> {sym} | {p['side'].upper()} {p['qty']} @ ${p['entry']:,.2f} | Stop: ${p['stop']:,.2f} | Target: ${p['target']:,.2f}")
    print("=" * 65 + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "hud":
        display_paper_hud()
    else:
        sym = sys.argv[1] if len(sys.argv) > 1 else "BTC/USDT"
        tf = sys.argv[2] if len(sys.argv) > 2 else "4h"
        res = run_paper_tick(sym, tf)
        display_paper_hud()
