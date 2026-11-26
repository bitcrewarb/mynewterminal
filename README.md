# Quant Terminal

A deterministic, research-only cryptocurrency strategy research workstation. This repository starts with a working foundation: Binance public OHLCV downloads, explicit data-quality reports, reusable technical features, deterministic strategy generation, conservative candle backtests, chronological holdout/walk-forward evaluation, SQLite campaign records, CSV export, and a PySide6 desktop interface.

This is a research tool, not investment advice or an execution system. It does not place live orders. Backtest results are hypothetical and sensitive to data quality, fees, slippage, and candle-level fill assumptions.

## Install and launch

Python 3.10+ (3.12 recommended):

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -e '.[desktop,parquet,dev]'
python main.py
```

A headless environment can use all research modules without installing PySide6:

```bash
pip install -e .
pytest
```

## Desktop workflow

1. In **Market data**, choose a Binance symbol, interval and UTC start/end dates, then download. Public Binance endpoints require no API key. Spot klines only are implemented in this initial release.
2. The downloaded candles are stored under `data/market/` (Parquet when PyArrow is installed; CSV fallback). Missing timestamps are reported, never synthesized.
3. Run data validation and inspect quality warnings before research.
4. Open a file through **Load CSV** if you have an existing OHLCV dataset. Required columns: `timestamp, open, high, low, close, volume`; timestamps must be UTC-compatible.
5. Choose the campaign size and seed. Generated configurations are unique and reproducible. Run screening and chronological holdout evaluation. All fills are simulated at the next candle open; when stop and target are both crossed in one candle, stop loss wins conservatively.
6. Select a result and export the campaign result table as CSV.

Experiments and app preferences are stored locally in `data/quant_terminal.sqlite3`. No credentials are required or stored.

## CLI examples

```bash
python -m quant_terminal.cli download --symbol BTCUSDT --interval 1h --start 2024-01-01 --end 2024-03-01
python -m quant_terminal.cli validate data/market/BTCUSDT_1h.parquet
python -m quant_terminal.cli research data/market/BTCUSDT_1h.parquet --count 250 --seed 7
```

Dates are interpreted as UTC. Binance rate limits are respected with bounded retry/backoff. Do not repeatedly request large ranges unnecessarily.

## Implemented research assumptions

- Candle timestamps represent Binance candle open time; incomplete current candles are excluded from downloaded files.
- EMA is computed from past/current close; indicator values are not shifted into the past. Signals are acted on at the *following candle open*.
- Screening is a lightweight deterministic engine and all reported finalists use the same conservative OHLC stop/target event logic. It is not a full exchange order-book simulator.
- Fees are charged on entry and exit, with configurable taker fee and slippage defaults. Funding, maker queue position, spread dynamics, partial fills and liquidation are not modeled.
- Chronological splits preserve ordering. The final holdout is not used to select the best strategy within the campaign; it is evaluated after in-sample ranking. Repeated user-run campaigns can still cause holdout overfitting.
- Sharpe uses per-trade returns scaled by square root of trade count; it is not an annualized time-series Sharpe. The UI/report calls this out.
- Strategies are limited to transparent EMA cross, RSI threshold, and Donchian breakout families in this initial release. SMC/ICT, portfolio allocation and advanced multiple-testing diagnostics are not yet implemented.

## Development and tests

```bash
pytest
```

Synthetic test fixtures are used only in tests, clearly labeled as fixtures. No synthetic price series is presented as downloaded/live market data. See `DEVELOPMENT_STATUS.md` for implemented scope, limitations, and next milestones.
