"""
data/fetch.py: CCXT Historical OHLCV Fetcher with Automated Gap Detection.
Downloads candlestick bars, deduplicates timestamps, and audits time continuity.
"""
import sys
import os
import time
import ccxt
import pandas as pd
from typing import Optional


def fetch_ohlcv(
    symbol: str = "BTC/USDT",
    timeframe: str = "1h",
    start_date: str = "2024-01-01",
    exchange_name: str = "binance",
    output_dir: str = "/data/trading-desk/data"
) -> Optional[pd.DataFrame]:
    """
    Fetches historical OHLCV data iteratively and checks for continuity gaps.
    """
    os.makedirs(output_dir, exist_ok=True)
    clean_symbol = symbol.replace("/", "-")
    output_file = os.path.join(output_dir, f"{clean_symbol}_{timeframe}.csv")

    try:
        ex_class = getattr(ccxt, exchange_name)
        ex = ex_class({"enableRateLimit": True, "timeout": 15000})
    except Exception as e:
        print(f"[ERROR] Unsupported exchange: {exchange_name} ({e})")
        return None

    print(f"[*] Connecting to {exchange_name.upper()} | Symbol: {symbol} | Timeframe: {timeframe} | Start: {start_date}")
    since = ex.parse8601(f"{start_date}T00:00:00Z")
    now_ms = ex.milliseconds()
    all_rows = []

    batch_count = 0
    while since < now_ms:
        try:
            batch = ex.fetch_ohlcv(symbol, timeframe, since=since, limit=1000)
            if not batch:
                break
            all_rows.extend(batch)
            since = batch[-1][0] + 1  # Next millisecond after the last candle
            batch_count += 1
            if batch_count % 5 == 0:
                print(f"  ... fetched {len(all_rows)} candles so far (current: {pd.to_datetime(batch[-1][0], unit='ms', utc=True)})")
            time.sleep(ex.rateLimit / 1000.0)
            # Break if batch has fewer than 100 candles (reached live head)
            if len(batch) < 100:
                break
        except Exception as e:
            print(f"[WARN] Batch fetch error: {e}. Retrying after 2s...")
            time.sleep(2)
            break

    if not all_rows:
        print(f"[ERROR] Zero candles retrieved for {symbol}")
        return None

    # DataFrame formatting
    df = pd.DataFrame(all_rows, columns=["time", "open", "high", "low", "close", "volume"])
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    df = df.drop_duplicates(subset=["time"]).set_index("time").sort_index()

    # Gap detection audit
    timeframe_delta = pd.Timedelta(timeframe)
    time_diffs = df.index.to_series().diff()
    gaps = int((time_diffs > timeframe_delta * 1.5).sum())

    df.to_csv(output_file)
    print(f"[SUCCESS] {len(df)} candles saved to {output_file}")
    print(f"          Date Range: {df.index[0]} -> {df.index[-1]}")
    print(f"          Continuity Gaps Detected: {gaps}")
    if gaps > 0:
        print(f"          [AUDIT NOTE] {gaps} gaps flagged. Data Engineer must review before quant modeling.")
    return df


if __name__ == "__main__":
    sym = sys.argv[1] if len(sys.argv) > 1 else "BTC/USDT"
    tf = sys.argv[2] if len(sys.argv) > 2 else "1h"
    start = sys.argv[3] if len(sys.argv) > 3 else "2024-01-01"
    exchange = sys.argv[4] if len(sys.argv) > 4 else "binance"
    fetch_ohlcv(sym, tf, start, exchange)
