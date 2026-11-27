#!/bin/bash
# cron_runner.sh: Periodic Execution Script for 24/7 Quant Trading Desk.
# Evaluates BTC and ETH market streams every scheduled cycle.

PROJECT_DIR="/data/trading-desk"
PYTHON_BIN="/home/ranjeet/miniconda3/bin/python"
LOG_FILE="$PROJECT_DIR/reports/paper_cron.log"

echo "=== [$(date -u +"%Y-%m-%d %H:%M:%S UTC")] DESK TICK START ===" >> "$LOG_FILE"

# Evaluate BTC/USDT 4h
$PYTHON_BIN $PROJECT_DIR/desk.py paper-run --symbol BTC/USDT --timeframe 4h >> "$LOG_FILE" 2>&1

# Run Bybit Multi-Coin Auto-Trader Cycle
$PYTHON_BIN $PROJECT_DIR/auto_trader_daemon.py --once >> "$LOG_FILE" 2>&1

echo "=== [$(date -u +"%Y-%m-%d %H:%M:%S UTC")] DESK TICK COMPLETE ===" >> "$LOG_FILE"
