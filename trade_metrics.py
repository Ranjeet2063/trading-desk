import pandas as pd
import numpy as np

def calculate_trade_level_metrics(df, fee_per_side=0.0010):
    df = df.copy()
    df["position"] = df["signal"].shift(1).fillna(0)
    
    # Identify trade entries and exits
    # A new trade begins when position changes from 0 to != 0 or flips sign
    trade_starts = (df["position"] != 0) & (df["position"] != df["position"].shift(1))
    
    # Group contiguous trade blocks
    trade_ids = (df["position"] != df["position"].shift(1)).cumsum()
    
    trades = []
    for tid, group in df.groupby(trade_ids):
        pos = group["position"].iloc[0]
        if pos == 0:
            continue
        # Cumulative return of holding this position across the bars
        # bar_return = (close - open) / open on entry, (close_t - close_{t-1}) / close_{t-1} on subsequent
        bar_rets = group["close"].pct_change().fillna(0)
        # Entry bar return from open to close:
        bar_rets.iloc[0] = (group["close"].iloc[0] - group["open"].iloc[0]) / group["open"].iloc[0]
        gross_trade_ret = (1 + pos * bar_rets).prod() - 1
        # Deduct entry and exit fees
        net_trade_ret = gross_trade_ret - (2 * fee_per_side)
        trades.append({
            "entry_time": group.index[0],
            "exit_time": group.index[-1],
            "pos": pos,
            "bars": len(group),
            "net_return": net_trade_ret
        })
    trades_df = pd.DataFrame(trades)
    return trades_df

print("Script written successfully")
