from __future__ import annotations

import numpy as np
import pandas as pd


def sma(series: pd.Series, period: int) -> pd.Series:
    _check(period)
    return series.rolling(period, min_periods=period).mean()


def ema(series: pd.Series, period: int) -> pd.Series:
    _check(period)
    return series.ewm(span=period, adjust=False, min_periods=period).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    _check(period)
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    loss = -delta.clip(upper=0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.mask((loss == 0) & (gain > 0), 100).mask((gain == 0) & (loss > 0), 0)


def atr(frame: pd.DataFrame, period: int = 14) -> pd.Series:
    _check(period)
    prev = frame.close.shift(1)
    tr = pd.concat([frame.high - frame.low, (frame.high - prev).abs(), (frame.low - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def donchian(frame: pd.DataFrame, period: int = 20) -> tuple[pd.Series, pd.Series]:
    _check(period)
    # Previous completed bars only, preventing current candle leakage into breakout threshold.
    return frame.high.shift(1).rolling(period, min_periods=period).max(), frame.low.shift(1).rolling(period, min_periods=period).min()


def _check(period: int) -> None:
    if period < 1:
        raise ValueError("period must be positive")


def causal_pivots(series: pd.Series, left: int = 3, right: int = 3) -> tuple[pd.Series, pd.Series]:
    """Return pivot-high/low values only on confirmation candle (right bars later)."""
    if left < 1 or right < 1:
        raise ValueError("left and right must be positive")
    high = pd.Series(np.nan, index=series.index, dtype=float)
    low = high.copy()
    values = series.to_numpy(dtype=float)
    for confirmed in range(left + right, len(values)):
        pivot = confirmed - right
        window = values[pivot-left:pivot+right+1]
        if values[pivot] == np.max(window) and np.count_nonzero(window == values[pivot]) == 1:
            high.iloc[confirmed] = values[pivot]
        if values[pivot] == np.min(window) and np.count_nonzero(window == values[pivot]) == 1:
            low.iloc[confirmed] = values[pivot]
    return high, low
