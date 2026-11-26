from __future__ import annotations

import numpy as np
import pandas as pd


def chronological_split(frame: pd.DataFrame, train: float = .6, validation: float = .2):
    if not 0 < train < 1 or not 0 <= validation < 1 or train + validation >= 1:
        raise ValueError("train and validation must be non-negative fractions whose sum is below one")
    n = len(frame)
    a, b = int(n * train), int(n * (train + validation))
    if a < 1 or b <= a or b >= n:
        raise ValueError("Not enough rows for requested chronological splits")
    return frame.iloc[:a].copy(), frame.iloc[a:b].copy(), frame.iloc[b:].copy()


def walk_forward(frame: pd.DataFrame, window: int, step: int, test_size: int):
    if min(window, step, test_size) < 1:
        raise ValueError("window, step and test_size must be positive")
    start = 0
    while start + window + test_size <= len(frame):
        yield frame.iloc[start:start+window].copy(), frame.iloc[start+window:start+window+test_size].copy()
        start += step


def bootstrap_trade_returns(returns, iterations: int = 1000, seed: int = 1) -> dict:
    values = np.asarray(returns, dtype=float)
    if iterations < 1:
        raise ValueError("iterations must be positive")
    if not len(values):
        return {"iterations": iterations, "median_return": 0.0, "return_ci_95": [0.0, 0.0], "probability_loss": 0.0}
    rng = np.random.default_rng(seed)
    sample = rng.choice(values, size=(iterations, len(values)), replace=True)
    totals = np.prod(1 + sample, axis=1) - 1
    return {"iterations": iterations, "median_return": float(np.median(totals)),
            "return_ci_95": [float(x) for x in np.quantile(totals, [.025, .975])],
            "probability_loss": float((totals < 0).mean())}


def evaluate_campaign(frame: pd.DataFrame, configs, *, seed: int = 1, fee_rate: float = .001, slippage: float = .0005):
    from .backtest import backtest
    train, validation, holdout = chronological_split(frame)
    output = []
    for config in configs:
        ins = backtest(train, config, fee_rate=fee_rate, slippage=slippage)
        val = backtest(validation, config, fee_rate=fee_rate, slippage=slippage)
        oos = backtest(holdout, config, fee_rate=fee_rate, slippage=slippage)
        output.append({"config": config.__dict__, "strategy_hash": config.config_hash,
            "in_sample_return_pct": ins["net_return_pct"], "in_sample_sharpe": ins["sharpe_per_trade"],
            "validation_return_pct": val["net_return_pct"], "oos_return_pct": oos["net_return_pct"],
            "oos_sharpe": oos["sharpe_per_trade"], "oos_trades": oos["trade_count"],
            "in_sample_max_dd_pct": ins["max_drawdown_pct"], "oos_max_dd_pct": oos["max_drawdown_pct"],
            "bootstrap": bootstrap_trade_returns([t["return_pct"] for t in backtest(holdout, config, fee_rate=fee_rate, slippage=slippage)["trades"]], seed=seed)})
    return sorted(output, key=lambda x: (x["in_sample_return_pct"], x["in_sample_sharpe"]), reverse=True)
