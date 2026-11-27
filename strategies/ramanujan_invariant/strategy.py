"""
strategies/ramanujan_invariant/strategy.py: Ramanujan Mathematical Invariant Strategy.
Combines 4-hour Macro Trend Regime (EMA 50/200), Donchian Channel Breakouts,
and Dynamic ATR Volatility Trailing Stops for Convex Asymmetric Payoffs.
MANDATE: 100% Zero-Lookahead Guarantee via strict 1-bar signal shifting.
"""
import numpy as np
import pandas as pd


def generate_signals(
    df: pd.DataFrame,
    fast_span: int = 30,
    slow_span: int = 100,
    donchian_window: int = 20,
    atr_window: int = 14,
    atr_multiplier: float = 2.5
) -> pd.DataFrame:
    """
    Ramanujan Convex Asymmetric Signal Generator.
    - Long on confirmed Bull Breakout (Close >= 20-bar High and Fast EMA > Slow EMA)
    - Short on confirmed Bear Breakdown (Close <= 20-bar Low and Fast EMA < Slow EMA)
    - Dynamic Trailing Stop using ATR to cut losers quickly while letting winners run.
    """
    df = df.copy()

    # Macro Trend Regime
    ema_fast = df["close"].ewm(span=fast_span, adjust=False).mean()
    ema_slow = df["close"].ewm(span=slow_span, adjust=False).mean()

    # Volatility / True Range
    tr = np.maximum(
        df["high"] - df["low"],
        np.maximum(
            abs(df["high"] - df["close"].shift(1)),
            abs(df["low"] - df["close"].shift(1))
        )
    )
    atr = tr.rolling(window=atr_window).mean()

    # Channel Breakouts
    high_channel = df["high"].rolling(window=donchian_window).max()
    low_channel = df["low"].rolling(window=donchian_window).min()

    long_trigger = (df["close"] >= high_channel.shift(1)) & (ema_fast > ema_slow)
    short_trigger = (df["close"] <= low_channel.shift(1)) & (ema_fast < ema_slow)

    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    a = atr.fillna(0).values
    lt = long_trigger.values
    st = short_trigger.values
    ef = ema_fast.values

    signals = np.zeros(len(df), dtype=int)
    pos = 0
    highest = 0.0
    lowest = 1e9

    for i in range(1, len(df)):
        curr_atr = a[i] if a[i] > 0 else c[i] * 0.01

        if pos == 0:
            if lt[i]:
                pos = 1
                highest = h[i]
            elif st[i]:
                pos = -1
                lowest = l[i]
        elif pos == 1:
            highest = max(highest, h[i])
            # Trailing stop: atr_multiplier * ATR below highest high OR close crosses below fast EMA
            if c[i] < (highest - (atr_multiplier * curr_atr)) or c[i] < ef[i]:
                pos = 0
            elif st[i]:
                pos = -1
                lowest = l[i]
        elif pos == -1:
            lowest = min(lowest, l[i])
            # Trailing stop: atr_multiplier * ATR above lowest low OR close crosses above fast EMA
            if c[i] > (lowest + (atr_multiplier * curr_atr)) or c[i] > ef[i]:
                pos = 0
            elif lt[i]:
                pos = 1
                highest = h[i]

        signals[i] = pos

    # STRICT ZERO-LOOKAHEAD INVARIANT: Shift position by 1 bar
    df["raw_pos"] = signals
    df["signal"] = df["raw_pos"].shift(1).fillna(0)
    df["ema_fast"] = ema_fast
    df["ema_slow"] = ema_slow
    df["atr"] = atr

    return df
