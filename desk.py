#!/usr/bin/env python3
"""
desk.py: Master CLI for the Autonomous Quant Trading Desk.
Unified control interface for data pipelines, backtests, risk engine, and verifier audits.
"""
import sys
import os
import argparse
import unittest

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from data.fetch import fetch_ohlcv
from risk.engine import Proposal, check_proposal


def run_tests():
    print("[*] Running Desk Invariant & Capital Preservation Suite...")
    loader = unittest.TestLoader()
    suite = loader.discover(os.path.join(PROJECT_ROOT, "risk"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


def main():
    parser = argparse.ArgumentParser(description="Autonomous Quant Trading Desk CLI")
    subparsers = parser.add_subparsers(dest="command", help="Desk commands")

    # Fetch Command
    p_fetch = subparsers.add_parser("fetch", help="Download and audit market candles")
    p_fetch.add_argument("--symbol", type=str, default="BTC/USDT")
    p_fetch.add_argument("--timeframe", type=str, default="1h")
    p_fetch.add_argument("--start", type=str, default="2024-01-01")
    p_fetch.add_argument("--exchange", type=str, default="binance")

    # Test/Backtest Command
    p_test = subparsers.add_parser("test", help="Run strategy backtest with 70/30 OOS partition")
    p_test.add_argument("--strategy", type=str, default="funding_reversion")
    p_test.add_argument("--data", type=str, default=os.path.join(PROJECT_ROOT, "data/BTC-USDT_1h.csv"))

    # Risk Check Command
    p_risk = subparsers.add_parser("check-risk", help="Validate trade proposal through Risk Wall")
    p_risk.add_argument("--symbol", type=str, required=True)
    p_risk.add_argument("--side", type=str, choices=["buy", "sell"], required=True)
    p_risk.add_argument("--entry", type=float, required=True)
    p_risk.add_argument("--stop", type=float, required=True)
    p_risk.add_argument("--target", type=float, required=True)
    p_risk.add_argument("--equity", type=float, default=10000.0)
    p_risk.add_argument("--pnl-today", type=float, default=0.0)

    # Audit Command
    subparsers.add_parser("audit", help="Run full system invariant unit test suite")

    # Paper Trading Run Command
    p_paper_run = subparsers.add_parser("paper-run", help="Execute live forward paper tick")
    p_paper_run.add_argument("--symbol", type=str, default="BTC/USDT")
    p_paper_run.add_argument("--timeframe", type=str, default="4h")
    p_paper_run.add_argument("--exchange", type=str, default="binance")

    # Paper HUD Status Command
    subparsers.add_parser("paper-status", help="Display real-time paper trading portfolio HUD")

    # Bybit Status Command
    subparsers.add_parser("bybit-status", help="Check Bybit account connectivity & balance")

    args = parser.parse_args()

    if args.command == "fetch":
        fetch_ohlcv(args.symbol, args.timeframe, args.start, args.exchange, os.path.join(PROJECT_ROOT, "data"))
    elif args.command == "test":
        cmd = f"/home/ranjeet/miniconda3/bin/python {os.path.join(PROJECT_ROOT, 'backtests/runner.py')} --data {args.data} --strategy {args.strategy}"
        os.system(cmd)
    elif args.command == "check-risk":
        p = Proposal(symbol=args.symbol, side=args.side, entry=args.entry, stop=args.stop, target=args.target)
        qty, status = check_proposal(p, args.equity, current_exposure=0.0, open_positions=0, pnl_today=args.pnl_today)
        print("\n" + "=" * 55)
        print("          RISK ENGINE GATE RESULT")
        print("=" * 55)
        print(f"Proposal:  {args.side.upper()} {args.symbol} @ {args.entry} (Stop: {args.stop}, Target: {args.target})")
        print(f"Account:   ${args.equity:,.2f} Equity | 24h PnL: ${args.pnl_today:,.2f}")
        print("-" * 55)
        print(f"Decision:  {status}")
        print("=" * 55 + "\n")
    elif args.command == "audit":
        ok = run_tests()
        sys.exit(0 if ok else 1)
    elif args.command == "paper-run":
        from execution.paper_trader import run_paper_tick, display_paper_hud
        run_paper_tick(args.symbol, args.timeframe, args.exchange)
        display_paper_hud()
    elif args.command == "paper-status":
        from execution.paper_trader import display_paper_hud
        display_paper_hud()
    elif args.command == "bybit-status":
        from execution.bybit_executor import check_bybit_account_health
        res = check_bybit_account_health()
        print("\n" + "=" * 55)
        print("          BYBIT ACCOUNT TELEMETRY")
        print("=" * 55)
        print(f"Status:      {res.get('status')}")
        if res.get('status') == 'CONNECTED':
            print(f"Mode:        {res.get('mode')}")
            print(f"Total USDT:  ${res.get('total_usdt'):,.2f}")
            print(f"Free USDT:   ${res.get('free_usdt'):,.2f}")
        else:
            print(f"Message:     {res.get('message')}")
        print("=" * 55 + "\n")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
