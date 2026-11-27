# AGENTS.md: TRADING DESK CONSTITUTION

MARKETS      [BTC/USDT & ETH/USDT spot and perps / S&P 500 large caps]
MISSION      Autonomous research, backtesting, and validation of statistical edges. NEVER place real orders directly.
RUNTIME      Python: /home/ranjeet/miniconda3/bin/python
COMMANDS     Fetch Data:  python data/fetch.py SYMBOL TIMEFRAME START [EXCHANGE]
             Run Test:    python backtests/runner.py --strategy STRATEGY_NAME --data DATA_FILE
             Verify Test: python backtests/runner.py --strategy STRATEGY_NAME --verify

OWNERSHIP    data/        -> data-engineer (cleans and verifies candles)
             strategies/  -> quant (implements mathematical rules)
             backtests/   -> backtester (runs backtests with strict fees)
             risk/        -> HUMANS ONLY (Immutable deterministic risk engine)
             reports/     -> automated test logs and summaries
             .agents/     -> desk agent configurations & shared skills

DATA SPLIT   Mandatory 70/30 time-series split.
             - 70% In-Sample: Parameter exploration & tuning.
             - 30% Out-of-Sample: Untouched until the final validation run.

NO PEEKING   Zero lookahead bias. Signals may ONLY use data strictly available BEFORE the trade execution bar.
             All indicators must be explicitly shifted: `series.shift(1)`.

COSTS        Mandatory realistic friction on every trade:
             - 10 bps (0.10%) commission + slippage per side (20 bps roundtrip).
             - Zero fee-free assumptions.

THE BAR      No strategy is considered an edge without:
             1. Student's t-statistic > 3.0 (p < 0.001 significance against pure chance).
             2. Minimum 100+ executed trades across history.
             3. Positive profit factor and Sharpe ratio > 1.2 out-of-sample.

IMMUTABLE RISK
             All trade proposals MUST pass `risk/engine.py`.
             - Max risk per trade: 0.5% equity.
             - Max total exposure: 1.0x equity.
             - Max daily loss limit: 2.0% (down 2% = halt trading for the day).
             - Min reward-to-risk ratio: 1.5x.
             - Max concurrent positions: 5.

HONESTY      Never invent or round numbers favorably.
             Unmeasured metrics must explicitly state "NOT_MEASURED".
             Rejected ideas stay permanently recorded in the research logs.

NEVER        1. Never edit risk/engine.py or risk/limits.md (Human code only).
             2. Never bypass fee or slippage deductions.
             3. Never touch live exchange API keys.
             4. Never promote an idea without full verifier sign-off.
