from __future__ import annotations

import numpy as np
import pandas as pd


def classify_regime(frame: pd.DataFrame, lookback: int = 50, volatility_quantile: float = .75) -> pd.Series:
    """Causal rule labels: rolling trend and volatility use no future data."""
    if lookback < 2:
        raise ValueError("lookback must be >= 2")
    returns = frame.close.pct_change()
    trend = frame.close / frame.close.shift(lookback) - 1
    vol = returns.rolling(lookback, min_periods=lookback).std()
    threshold = vol.expanding(min_periods=lookback).quantile(volatility_quantile).shift(1)
    labels = pd.Series("sideways", index=frame.index, dtype="object")
    labels.loc[trend > .03] = "bull_trend"
    labels.loc[trend < -.03] = "bear_trend"
    labels.loc[vol > threshold] = labels.loc[vol > threshold].map(lambda x: f"high_vol_{x}")
    return labels.where(trend.notna(), "insufficient_history")


def transition_matrix(labels: pd.Series) -> pd.DataFrame:
    pairs = pd.DataFrame({"from": labels.iloc[:-1].to_numpy(), "to": labels.iloc[1:].to_numpy()})
    counts = pd.crosstab(pairs["from"], pairs["to"], normalize="index")
    return counts.fillna(0.0)
