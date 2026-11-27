# 🏛️ Autonomous Quant Trading Desk

A high-rigor, 24/7 multi-agent quantitative trading system built on Google Antigravity architecture, mathematical invariants, and zero-AI risk walls.

---

## ⚡ Core Architecture

```text
trading-desk/
├── desk.py                  # Master CLI Interface
├── AGENTS.md                # Desk Constitution & Strict Non-Negotiable Rules
├── risk/
│   ├── engine.py            # IMMUTABLE RISK WALL (Zero AI - Deterministic Code)
│   ├── limits.md            # Capital Preservation Rules
│   └── test_engine.py       # 100% Green Unit Test Suite
├── data/
│   └── fetch.py             # CCXT Candle Fetcher with Automated Gap Audit
├── backtests/
│   └── runner.py            # 70/30 OOS Partition Engine with Realistic Friction (20 bps)
├── strategies/
│   ├── ramanujan_invariant/ # Dual-Regime Macro Trend & ATR Trailing Stop Strategy
│   └── funding_reversion/   # Volatility Mean-Reversion Strategy
├── execution/
│   ├── paper_trader.py      # Real-time Forward Paper Execution Node
│   └── bybit_executor.py    # Shielded Bybit Linear Perpetuals Execution Router
├── reports/                 # Telemetry HUD & Paper Ledger (Git Ignored)
└── .agents/
    ├── agents/              # 6 Desk Agent Roles (Head of Research, Quant, Verifier, etc.)
    └── skills/              # Shared Verification Checklists (backtest-checks)
```

---

## 🛡️ Immutable Risk Wall (`risk/engine.py`)

No trade proposal reaches execution without mathematical validation through the deterministic risk engine:

* **Per-Trade Risk Budget**: Maximum **0.5%** of total equity.
* **Account Exposure Ceiling**: Maximum **1.0x** portfolio equity.
* **Daily Drawdown Circuit Breaker**: Down **2.0%** in 24 hours = automated trading halt.
* **Minimum Reward-to-Risk**: **1.50x** (Trades with reward < 1.5x stop distance are rejected).
* **Position Concurrency Cap**: Maximum **5** open positions simultaneously.

---

## 🔬 Mathematical Invariants & Verification

1. **Strict 70/30 Data Partitioning**: Strategies are tuned on the first 70% in-sample data; the remaining 30% out-of-sample data remains completely untouched until the final audit.
2. **Zero Lookahead Guarantee**: Every signal vector is strictly shifted by 1 bar (`series.shift(1)`).
3. **Realistic Friction Modeling**: Mandatory 10 bps per side (20 bps roundtrip) deducted on every entry and exit.
4. **Statistical Significance Gate**: $t$-statistic $\ge 3.0$ ($p < 0.001$) and 100+ out-of-sample trades required before live promotion.

---

## 🚀 Quickstart CLI

### 1. Run Invariant Audit
```bash
python desk.py audit
```

### 2. Fetch Deep Historical Candles
```bash
python desk.py fetch --symbol BTC/USDT --timeframe 4h --start 2022-01-01
```

### 3. Backtest Strategy (70/30 Partition)
```bash
python desk.py test --strategy ramanujan_invariant --data data/BTC-USDT_4h.csv
```

### 4. Check Real-Time Paper Trading HUD
```bash
python desk.py paper-status
```

### 5. Check Bybit Connection & Account Telemetry
```bash
python desk.py bybit-status
```

---

## 📜 License
MIT License. Free for research, quantitative testing, and algorithmic trading.
