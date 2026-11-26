from __future__ import annotations

from dataclasses import asdict
import numpy as np
import pandas as pd

from .indicators import atr, donchian, ema, rsi
from .strategy_generator import StrategyConfig


def entry_signal(frame: pd.DataFrame, config: StrategyConfig) -> pd.Series:
    close = frame.close.astype(float)
    if config.family == "ema_cross":
        fast, slow = ema(close, config.fast), ema(close, config.slow)
        signal = (fast > slow) & (fast.shift(1) <= slow.shift(1)) if config.direction == "long" else (fast < slow) & (fast.shift(1) >= slow.shift(1))
    elif config.family == "rsi_reversal":
        value = rsi(close)
        threshold = config.threshold
        signal = (value < threshold) & (value.shift(1) >= threshold) if config.direction == "long" else (value > threshold) & (value.shift(1) <= threshold)
    elif config.family == "donchian_breakout":
        upper, lower = donchian(frame, config.channel)
        signal = close > upper if config.direction == "long" else close < lower
    else:
        raise ValueError(f"Unsupported strategy family: {config.family}")
    return signal.fillna(False).astype(bool)


def backtest(frame: pd.DataFrame, config: StrategyConfig, *, initial_cash: float = 10_000,
             fee_rate: float = .001, slippage: float = .0005) -> dict:
    """Single position, next-open entries; conservative stop-first candle ambiguity."""
    if frame.empty or len(frame) < 3:
        raise ValueError("At least three candles are required")
    if initial_cash <= 0 or fee_rate < 0 or slippage < 0:
        raise ValueError("Invalid capital or cost assumptions")
    signals = entry_signal(frame, config).to_numpy()
    av = atr(frame).to_numpy(dtype=float)
    o, h, l, c = (frame[x].to_numpy(dtype=float) for x in ("open", "high", "low", "close"))
    side = 1 if config.direction == "long" else -1
    cash, qty = float(initial_cash), 0.0
    entry = stop = target = 0.0
    trades: list[dict] = []
    equity = np.full(len(frame), initial_cash, dtype=float)
    for i in range(1, len(frame)):
        if qty:
            exit_price, reason = None, None
            if side == 1:
                if l[i] <= stop:
                    exit_price, reason = stop, "stop"
                elif h[i] >= target:
                    exit_price, reason = target, "target"
            else:
                if h[i] >= stop:
                    exit_price, reason = stop, "stop"
                elif l[i] <= target:
                    exit_price, reason = target, "target"
            if exit_price is not None:
                fill = exit_price * (1 - slippage * side)
                gross = qty * (fill - entry) * side
                exit_fee = abs(qty * fill) * fee_rate
                cash += gross - exit_fee
                trades.append({"entry_index": entry_i, "exit_index": i, "side": config.direction,
                               "entry": entry, "exit": fill, "gross_pnl": gross,
                               "fees": entry_fee + exit_fee, "net_pnl": gross - entry_fee - exit_fee,
                               "return_pct": (fill / entry - 1) * side - 2 * fee_rate - 2 * slippage,
                               "reason": reason})
                qty, entry = 0.0, 0.0
        # Signal on closed candle i-1; enter at this candle's open.
        if qty == 0 and signals[i - 1] and np.isfinite(av[i - 1]) and av[i - 1] > 0:
            entry = o[i] * (1 + slippage * side)
            risk_distance = av[i - 1] * config.stop_atr
            target_distance = av[i - 1] * config.target_atr
            stop, target = entry - side * risk_distance, entry + side * target_distance
            qty = cash / entry
            entry_fee = abs(qty * entry) * fee_rate
            cash -= entry_fee
            entry_i = i
        equity[i] = cash + (qty * c[i] * side if qty else 0)
    # Liquidate open position at last close to avoid hiding its result.
    if qty:
        fill = c[-1] * (1 - slippage * side)
        gross = qty * (fill - entry) * side
        exit_fee = abs(qty * fill) * fee_rate
        cash += gross - exit_fee
        trades.append({"entry_index": entry_i, "exit_index": len(frame)-1, "side": config.direction,
                       "entry": entry, "exit": fill, "gross_pnl": gross, "fees": entry_fee+exit_fee,
                       "net_pnl": gross-entry_fee-exit_fee,
                       "return_pct": (fill/entry-1)*side-2*fee_rate-2*slippage, "reason": "end_of_data"})
        equity[-1] = cash
    return summarize(equity, trades, initial_cash)


def summarize(equity: np.ndarray, trades: list[dict], initial_cash: float) -> dict:
    returns = np.array([t["return_pct"] for t in trades], dtype=float)
    net = np.array([t["net_pnl"] for t in trades], dtype=float)
    wins, losses = net[net > 0], net[net < 0]
    peak = np.maximum.accumulate(equity)
    drawdown = np.divide(equity - peak, peak, out=np.zeros_like(equity), where=peak != 0)
    std = returns.std(ddof=1) if len(returns) > 1 else 0.0
    sharpe_per_trade = float(returns.mean() / std * np.sqrt(len(returns))) if std > 0 else 0.0
    gross_profit = wins.sum() if len(wins) else 0.0
    gross_loss = abs(losses.sum()) if len(losses) else 0.0
    return {"initial_cash": initial_cash, "final_cash": float(equity[-1]),
            "net_return_pct": float((equity[-1]/initial_cash-1)*100), "trade_count": len(trades),
            "win_rate_pct": float((net > 0).mean()*100) if len(net) else 0.0,
            "profit_factor": float(gross_profit/gross_loss) if gross_loss else (float("inf") if gross_profit else 0.0),
            "sharpe_per_trade": sharpe_per_trade, "max_drawdown_pct": float(abs(drawdown.min())*100),
            "expectancy": float(net.mean()) if len(net) else 0.0,
            "average_win": float(wins.mean()) if len(wins) else 0.0,
            "average_loss": float(losses.mean()) if len(losses) else 0.0,
            "total_fees": float(sum(t["fees"] for t in trades)),
            "equity_curve": equity.tolist(), "trades": trades}


def evaluate_config(frame: pd.DataFrame, config: StrategyConfig, **kwargs) -> dict:
    result = backtest(frame, config, **kwargs)
    return {"config": asdict(config), "strategy_hash": config.config_hash,
            **{k: v for k, v in result.items() if k not in ("equity_curve", "trades")}}
