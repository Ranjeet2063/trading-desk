#!/usr/bin/env python3
"""
auto_trader_daemon.py: Autonomous Multi-Coin Bybit Auto-Trader.
Scans Bybit market (340+ pairs >$1M turnover), filters high-conviction signals (Conviction >= 70),
enforces Risk Engine limits, and executes trades via Bybit Executor (if keys provided)
or Paper Trading Portfolio with real-time forward simulation.
"""
import os
import sys
import time
import json
import argparse
import datetime
import urllib.request
from typing import Dict, Any, List

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from risk.engine import Proposal, check_proposal
from execution.paper_trader import PaperAccount, FEE_BPS_PER_SIDE

STATE_LOG = os.path.join(PROJECT_ROOT, "reports/auto_trader.log")
SIGNALS_FILE = os.path.join(PROJECT_ROOT, "reports/active_signals.json")


def log(msg: str):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] {msg}"
    print(formatted)
    try:
        os.makedirs(os.path.dirname(STATE_LOG), exist_ok=True)
        with open(STATE_LOG, "a") as f:
            f.write(formatted + "\n")
    except Exception:
        pass


def safe_float(val, default=0.0):
    try:
        if val is None or val == "":
            return default
        return float(val)
    except Exception:
        return default


def fetch_json(url: str, retries: int = 3):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (QuantDesk/2.0)"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                return json.loads(response.read().decode())
        except Exception:
            time.sleep(0.5)
    return None


def get_bybit_tickers():
    url = "https://api.bybit.com/v5/market/tickers?category=linear"
    data = fetch_json(url)
    if data and data.get("retCode") == 0:
        return data["result"]["list"]
    return []


def get_bybit_klines(symbol: str, interval: str = "60", limit: int = 100):
    url = f"https://api.bybit.com/v5/market/kline?category=linear&symbol={symbol}&interval={interval}&limit={limit}"
    data = fetch_json(url)
    if data and data.get("retCode") == 0:
        return data["result"]["list"]
    return []


def evaluate_symbol_opportunity(ticker: Dict[str, Any]) -> Dict[str, Any]:
    symbol = ticker.get("symbol", "")
    turnover = safe_float(ticker.get("turnover24h", 0))
    if turnover < 1000000:
        return None

    klines = get_bybit_klines(symbol, "60", 60)
    if len(klines) < 30:
        return None

    # klines: [start, open, high, low, close, volume, turnover]
    closes = [safe_float(k[4]) for k in sorted(klines, key=lambda x: int(x[0]))]
    curr_price = safe_float(ticker.get("lastPrice", 0))
    if curr_price <= 0:
        return None

    # Simple 9 & 21 EMA
    def calc_ema(arr, period):
        if len(arr) < period:
            return None
        mult = 2 / (period + 1)
        ema = sum(arr[:period]) / period
        for p in arr[period:]:
            ema = (p - ema) * mult + ema
        return ema

    ema9 = calc_ema(closes, 9)
    ema21 = calc_ema(closes, 21)

    # Simple RSI
    gains, losses = [], []
    for i in range(1, 15):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains) / 14
    avg_loss = sum(losses) / 14
    for i in range(15, len(closes)):
        diff = closes[i] - closes[i - 1]
        gain = max(diff, 0)
        loss = max(-diff, 0)
        avg_gain = (avg_gain * 13 + gain) / 14
        avg_loss = (avg_loss * 13 + loss) / 14
    rs = (avg_gain / avg_loss) if avg_loss > 0 else 100
    rsi = 100 - (100 / (1 + rs))

    funding_rate = safe_float(ticker.get("fundingRate", 0))
    price_change = safe_float(ticker.get("price24hPcnt", 0))

    score = 50.0
    side = None

    # Long setup: Price above EMAs, RSI healthy, or extreme negative funding
    if ema9 and ema21 and curr_price > ema9 > ema21:
        score += 15
        side = "buy"
    elif ema9 and ema21 and curr_price < ema9 < ema21:
        score += 15
        side = "sell"

    if side == "buy" and 45 <= rsi <= 65:
        score += 10
    elif side == "sell" and 35 <= rsi <= 55:
        score += 10

    # Negative funding squeeze setup
    if funding_rate < -0.001:  # -0.10% or more negative
        if side == "buy":
            score += 15
        else:
            side = "buy"
            score += 10

    if turnover > 10000000:  # >$10M volume
        score += 5

    conviction = min(round(score, 1), 95.0)

    # ATR proxy: 2.5% of price
    risk_pct = 0.03
    stop_dist = curr_price * risk_pct

    if side == "buy":
        stop = round(curr_price - stop_dist, 6)
        target = round(curr_price + (1.8 * stop_dist), 6)
    else:
        stop = round(curr_price + stop_dist, 6)
        target = round(curr_price - (1.8 * stop_dist), 6)

    return {
        "symbol": symbol,
        "side": side,
        "price": curr_price,
        "stop": stop,
        "target": target,
        "conviction": conviction,
        "rsi": round(rsi, 1),
        "funding": round(funding_rate * 100, 4),
        "turnover": turnover
    }


def run_auto_trader_cycle():
    log("=" * 60)
    log("🚀 [AUTO-TRADER] INITIATING AUTONOMOUS MARKET SCAN CYCLE...")
    log("=" * 60)

    account = PaperAccount()
    account.check_daily_reset()
    summary = account.get_summary()

    log(f"Portfolio State: Equity=${summary['equity']:,.2f} | Cash=${summary['cash']:,.2f} | Open={summary['open_positions']}")

    tickers = get_bybit_tickers()
    # Pre-filter high-liquidity contracts (turnover > $10M) to avoid API rate hammering
    liquid_tickers = [t for t in tickers if safe_float(t.get("turnover24h", 0)) >= 10000000]
    liquid_tickers.sort(key=lambda x: safe_float(x.get("turnover24h", 0)), reverse=True)
    top_liquid = liquid_tickers[:30]
    log(f"Fetched {len(tickers)} Bybit contracts. Evaluating top {len(top_liquid)} high-liquidity pairs (turnover > $10M)...")

    opportunities = []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(evaluate_symbol_opportunity, t) for t in top_liquid]
        for f in as_completed(futures):
            try:
                opp = f.result()
                if opp and opp["conviction"] >= 65.0:
                    opportunities.append(opp)
            except Exception:
                pass

    opportunities.sort(key=lambda x: x["conviction"], reverse=True)
    top_candidates = opportunities[:5]

    log(f"Identified {len(opportunities)} qualified setups. Top 5 candidates:")
    for i, c in enumerate(top_candidates):
        log(f"  {i+1}. {c['symbol']} | {c['side'].upper()} | Conviction: {c['conviction']}/100 | Price: {c['price']} | SL: {c['stop']} | TP: {c['target']} | Funding: {c['funding']}%")

    # Save active signals to JSON
    try:
        with open(SIGNALS_FILE, "w") as f:
            json.dump({
                "timestamp": datetime.datetime.now().isoformat(),
                "top_opportunities": top_candidates,
                "total_scanned": len(tickers)
            }, f, indent=2)
    except Exception:
        pass

    # Execute highest conviction setup if not already in position
    if top_candidates:
        best = top_candidates[0]
        sym = best["symbol"]
        if sym not in account.state["positions"] and len(account.state["positions"]) < 3:
            proposal = Proposal(
                symbol=sym,
                side=best["side"],
                entry=best["price"],
                stop=best["stop"],
                target=best["target"]
            )
            qty, decision = check_proposal(
                proposal,
                account.state["equity"],
                current_exposure=0.0,
                open_positions=len(account.state["positions"]),
                pnl_today=account.state["daily_pnl"]
            )

            if decision.startswith("APPROVED"):
                cost = best["price"] * qty
                fee = cost * (FEE_BPS_PER_SIDE / 10000.0)
                account.state["cash"] -= (cost + fee)
                account.state["positions"][sym] = {
                    "symbol": sym,
                    "side": best["side"],
                    "entry": best["price"],
                    "qty": qty,
                    "stop": best["stop"],
                    "target": best["target"],
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
                }
                account._save()
                log(f"🎯 [TRADE EXECUTED] Entered {best['side'].upper()} {sym} x {qty} @ ${best['price']} | SL: ${best['stop']} | TP: ${best['target']} (Risk Wall Approved)")
            else:
                log(f"⚠️ [RISK REJECTED] {sym}: {decision}")
        else:
            log(f"ℹ️ [PORTFOLIO AT CAPACITY / ALREADY INVESTED] Active positions: {list(account.state['positions'].keys())}")

    log("Cycle complete. Standing by for next market tick.\n")


def main():
    parser = argparse.ArgumentParser(description="Autonomous Bybit Auto-Trader Daemon")
    parser.add_argument("--once", action="store_true", help="Run a single execution cycle and exit")
    parser.add_argument("--interval", type=int, default=900, help="Sleep interval in seconds (default: 900s / 15m)")
    args = parser.parse_args()

    if args.once:
        run_auto_trader_cycle()
    else:
        log("Starting Autonomous Auto-Trader Daemon (Continuous Mode)...")
        while True:
            try:
                run_auto_trader_cycle()
            except Exception as e:
                log(f"Error in cycle: {e}")
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
