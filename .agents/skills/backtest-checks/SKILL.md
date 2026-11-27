---
name: backtest-checks
description: Rigorous quantitative verification checklist for all trading desk backtests.
---
# Backtest Verification Invariants

Before any strategy or finding is accepted into reports or promoted to paper trading, the Verifier must confirm:

- [ ] **Data Partitioning**: Dataset is strictly partitioned by timestamp. The final 30% out-of-sample data was completely untouched during indicator parameter selection.
- [ ] **Zero Lookahead Guarantee**: Every indicator input and execution signal is explicitly shifted by $\ge 1$ bar (`series.shift(1)`). No trade occurs on the close price of the bar that computed the signal.
- [ ] **Realistic Friction**: Transaction fee $\ge 10$ bps per side plus slippage deducted on both entry and exit (minimum 20 bps roundtrip).
- [ ] **Continuity Audit**: Underlying OHLCV candle data verified for missing delisted bars, sudden price splits, and timestamps audited.
- [ ] **Statistical Significance**: Student's $t$-statistic $\ge 3.0$ ($p < 0.001$) against the null hypothesis of pure random drift.
- [ ] **Sample Depth**: Minimum 100+ executed trades in the out-of-sample period.
- [ ] **Risk Engine Conformance**: Strategy orders pass `risk/engine.py` boundaries (Max 0.5% risk/trade, Max 1x exposure, Max 5 positions).
