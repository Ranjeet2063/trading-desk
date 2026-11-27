"""
strategies/funding_reversion/strategy.py: Statistical Mean-Reversion Strategy.
Generates buy/sell signals on extreme statistical deviations from rolling VWAP/EMA anchors.
MANDATE: Signals must be strictly shifted by 1 bar to eliminate lookahead bias.
"""
import pandas as pd
import numpy as np


def generate_signals(
    df: pd.DataFrame,
    lookback_window: int = 24,
    deviation_std: float = 2.0
) -> pd.DataFrame:
    """
    Computes Bollinger / Volatility mean-reversion signals.
    Signal = 1 (Buy/Long), -1 (Sell/Short), 0 (Cash/Neutral).
    """
    df = df.copy()

    # Base indicators computed strictly on close price
    rolling_mean = df["close"].rolling(window=lookback_window).mean()
    rolling_std = df["close"].rolling(window=lookback_window).std()

    upper_band = rolling_mean + (deviation_std * rolling_std)
    lower_band = rolling_mean - (deviation_std * rolling_std)

    raw_signal = pd.Series(0, index=df.index, dtype=int)

    # Buy when price dips below lower band (oversold mean reversion)
    raw_signal[df["close"] < lower_band] = 1

    # Sell/Short when price pierces upper band (overbought mean reversion)
    raw_signal[df["close"] > upper_band] = -1

    # Close position when price crosses back to rolling mean
    reverted_long = (df["close"] >= rolling_mean) & (raw_signal.shift(1) == 1)
    reverted_short = (df["close"] <= rolling_mean) & (raw_signal.shift(1) == -1)
    raw_signal[reverted_long | reverted_short] = 0

    # Replace 0 with NaN and forward-fill active position until exit trigger
    clean_pos = raw_signal.copy()
    clean_pos[clean_pos == 0] = np.nan
    position = clean_pos.ffill().fillna(0)

    # STRICT INVARIANT: Shift signal by 1 period so trade occurs on NEXT bar open
    df["signal"] = position.shift(1).fillna(0)

    return df
