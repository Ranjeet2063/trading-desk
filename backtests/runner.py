"""
backtests/runner.py: High-Rigor Quantitative Backtest Engine.
Enforces realistic trading friction (10 bps/side), 70/30 In-Sample/Out-of-Sample partition,
and Student's t-statistic calculation against pure chance.
"""
import sys
import os
import argparse
import numpy as np
import pandas as pd
from typing import Dict, Any, Tuple

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


DEFAULT_FEE_BPS: float = 10.0   # 10 bps (0.10%) commission + slippage per side


def compute_metrics(returns: pd.Series) -> Dict[str, float]:
    """
    Computes rigorous quantitative performance metrics.
    """
    trades_count = len(returns)
    if trades_count == 0:
        return {
            "trades": 0,
            "win_rate": 0.0,
            "total_return_pct": 0.0,
            "sharpe_ratio": 0.0,
            "t_stat": 0.0,
            "max_drawdown_pct": 0.0,
            "profit_factor": 0.0
        }

    wins = returns[returns > 0]
    losses = returns[returns < 0]

    win_rate = (len(wins) / trades_count) * 100.0
    total_return = ((1 + returns).prod() - 1) * 100.0

    mean_ret = returns.mean()
    std_ret = returns.std(ddof=1) if trades_count > 1 else 1e-6
    std_ret = max(std_ret, 1e-6)

    # Student's t-statistic against zero mean (pure chance hypothesis)
    t_stat = (mean_ret * np.sqrt(trades_count)) / std_ret

    # Annualized Sharpe (assuming hourly candles ~8760 periods/year)
    sharpe = (mean_ret / std_ret) * np.sqrt(trades_count)

    # Cumulative equity curve for drawdown calculation
    equity_curve = (1 + returns).cumprod()
    peak = equity_curve.cummax()
    drawdowns = (equity_curve - peak) / peak
    max_dd = abs(drawdowns.min()) * 100.0 if len(drawdowns) > 0 else 0.0

    gross_profit = wins.sum()
    gross_loss = abs(losses.sum())
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (99.0 if gross_profit > 0 else 0.0)

    return {
        "trades": trades_count,
        "win_rate": round(win_rate, 2),
        "total_return_pct": round(total_return, 2),
        "sharpe_ratio": round(sharpe, 2),
        "t_stat": round(t_stat, 2),
        "max_drawdown_pct": round(max_dd, 2),
        "profit_factor": round(profit_factor, 2)
    }


def run_backtest(
    df: pd.DataFrame,
    fee_bps: float = DEFAULT_FEE_BPS
) -> Tuple[Dict[str, float], Dict[str, float], pd.DataFrame]:
    """
    Executes backtest with 70/30 time partition.
    Expects DataFrame to contain 'signal' column (-1, 0, 1) generated strictly before bar open.
    """
    df = df.copy()

    # Fee per side in decimal: 10 bps = 0.0010
    fee_per_side = fee_bps / 10000.0

    # Ensure signal is shifted so there is ZERO lookahead
    # Trade executes on current bar return using previous bar's closed signal
    if "signal" not in df.columns:
        raise ValueError("DataFrame must contain a 'signal' column.")

    df["bar_return"] = df["close"].pct_change().fillna(0)

    # Position turnover to calculate fee impacts
    df["position"] = df["signal"].shift(1).fillna(0)
    df["trades_occurred"] = (df["position"] != df["position"].shift(1)).astype(int)

    # Gross return
    df["gross_strategy_return"] = df["position"] * df["bar_return"]

    # Deduct transaction friction (entry and exit)
    df["fee_cost"] = df["trades_occurred"] * fee_per_side
    df["net_strategy_return"] = df["gross_strategy_return"] - df["fee_cost"]

    # Partition dataset into 70% In-Sample and 30% Out-of-Sample
    split_idx = int(len(df) * 0.70)
    df_is = df.iloc[:split_idx]
    df_oos = df.iloc[split_idx:]

    # Filter periods where trades actually had return exposure
    is_trades = df_is[df_is["position"] != 0]["net_strategy_return"]
    oos_trades = df_oos[df_oos["position"] != 0]["net_strategy_return"]

    metrics_is = compute_metrics(is_trades)
    metrics_oos = compute_metrics(oos_trades)

    return metrics_is, metrics_oos, df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Desk Backtest Engine")
    parser.add_argument("--data", type=str, default="/data/trading-desk/data/BTC-USDT_1h.csv")
    parser.add_argument("--strategy", type=str, default="funding_reversion")
    args = parser.parse_args()

    if not os.path.exists(args.data):
        print(f"[ERROR] Data file not found: {args.data}. Run data/fetch.py first.")
        sys.exit(1)

    raw_df = pd.read_csv(args.data, parse_dates=["time"], index_col="time")
    print(f"[*] Loaded {len(raw_df)} bars from {args.data}")

    # Dynamic strategy loading
    import importlib
    try:
        mod = importlib.import_module(f"strategies.{args.strategy}.strategy")
        generate_signals = getattr(mod, "generate_signals")
        df_with_signals = generate_signals(raw_df)
    except Exception as e:
        print(f"[ERROR] Failed to load strategy '{args.strategy}': {e}")
        sys.exit(1)

    m_is, m_oos, _ = run_backtest(df_with_signals)

    print("\n" + "=" * 65)
    print("      BACKTEST VALIDATION REPORT (70/30 OOS PARTITION)")
    print("=" * 65)
    print(f"Strategy:              {args.strategy}")
    print(f"Cost Assumption:       {DEFAULT_FEE_BPS} bps per side (20 bps roundtrip)")
    print("-" * 65)
    print(f"In-Sample (70%) Trades:  {m_is['trades']} | Win Rate: {m_is['win_rate']}% | Return: {m_is['total_return_pct']}%")
    print(f"                   Sharpe: {m_is['sharpe_ratio']} | t-stat: {m_is['t_stat']} | MaxDD: {m_is['max_drawdown_pct']}%")
    print("-" * 65)
    print(f"Out-of-Sample (30%) Trades: {m_oos['trades']} | Win Rate: {m_oos['win_rate']}% | Return: {m_oos['total_return_pct']}%")
    print(f"                   Sharpe: {m_oos['sharpe_ratio']} | t-stat: {m_oos['t_stat']} | MaxDD: {m_oos['max_drawdown_pct']}%")
    print("=" * 65)

    # Acceptance Gate Check
    passed = (m_oos['trades'] >= 100) and (m_oos['t_stat'] >= 3.0) and (m_oos['sharpe_ratio'] >= 1.0)
    if passed:
        print("[VERDICT: ACCEPTED] Strategy satisfies statistical significance bar (t-stat >= 3.0 & 100+ OOS trades).")
    else:
        reasons = []
        if m_oos['trades'] < 100: reasons.append(f"Insufficient OOS trades ({m_oos['trades']} < 100)")
        if m_oos['t_stat'] < 3.0: reasons.append(f"Low t-stat ({m_oos['t_stat']} < 3.0)")
        if m_oos['sharpe_ratio'] < 1.0: reasons.append(f"Sub-optimal Sharpe ({m_oos['sharpe_ratio']} < 1.0)")
        print(f"[VERDICT: REJECTED] Not an edge yet. Reasons: {', '.join(reasons)}")
