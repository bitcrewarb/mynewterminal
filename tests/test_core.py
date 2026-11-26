from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quant_terminal.data_quality import validate_ohlcv
from quant_terminal.indicators import causal_pivots, donchian, ema, rsi
from quant_terminal.strategy_generator import generate_strategies
from quant_terminal.backtest import backtest
from quant_terminal.validation import bootstrap_trade_returns, chronological_split


@pytest.fixture
def candles():
    # Synthetic deterministic fixture only; never used as market data in the app.
    close = np.array([100, 101, 100, 102, 103, 101, 104, 106, 105, 107, 108, 106, 109, 110, 108, 111, 112, 110, 113, 114, 112, 115, 116, 114, 117, 118, 116, 119, 120, 118, 121, 122, 120, 123, 124, 122, 125, 126, 124, 127, 128, 126, 129, 130, 128, 131, 132, 130, 133, 134, 132, 135, 136, 134, 137, 138, 136, 139, 140, 138], dtype=float)
    return pd.DataFrame({"timestamp":pd.date_range("2024-01-01",periods=len(close),freq="h",tz="UTC"),"open":close,"high":close+1,"low":close-1,"close":close,"volume":np.ones(len(close))})


def test_data_quality_reports_gaps(candles):
    report=validate_ohlcv(candles,"1h")
    assert report.valid and report.gaps == 0
    broken=candles.drop(index=5).reset_index(drop=True)
    assert validate_ohlcv(broken,"1h").gaps == 1


def test_ohlc_invalid_and_duplicate(candles):
    bad=candles.copy();bad.loc[0,"high"]=bad.loc[0,"low"]-1
    assert not validate_ohlcv(pd.concat([bad,bad.iloc[[0]]])).valid


def test_indicator_causality_and_values():
    x=pd.Series([1.,2.,3.,4.,5.])
    assert np.isnan(ema(x,3).iloc[1]) and ema(x,3).iloc[2] == pytest.approx(2.25)
    upper,_=donchian(pd.DataFrame({"high":x,"low":x}),2)
    assert upper.iloc[2] == 2
    assert rsi(pd.Series(range(20),dtype=float)).iloc[-1] == 100


def test_pivots_confirmed_later():
    high,_=causal_pivots(pd.Series([1,3,2,1,2,1]),left=1,right=1)
    assert np.isnan(high.iloc[1]) and high.iloc[2] == 3


def test_strategy_generation_is_unique_reproducible():
    a=generate_strategies(50,seed=11);b=generate_strategies(50,seed=11)
    assert [x.config_hash for x in a] == [x.config_hash for x in b]
    assert len({x.config_hash for x in a}) == 50


def test_backtest_reports_and_costs(candles):
    cfg=generate_strategies(1,seed=2)[0]
    result=backtest(candles,cfg)
    assert result["final_cash"] > 0 and result["total_fees"] >= 0
    assert result["trade_count"] == len(result["trades"])


def test_chronological_split(candles):
    train,valid,test=chronological_split(candles)
    assert train.timestamp.max() < valid.timestamp.min() < test.timestamp.min()
    assert len(train)+len(valid)+len(test)==len(candles)


def test_bootstrap_deterministic():
    assert bootstrap_trade_returns([.1,-.05],100,4)==bootstrap_trade_returns([.1,-.05],100,4)
