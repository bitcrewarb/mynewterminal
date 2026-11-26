# Development status

## Completed in this repository milestone
- Python package structure, dependency metadata, logging, local paths and SQLite experiment catalog.
- Binance public spot OHLCV downloader with pagination, retry/backoff, UTC handling, incremental file merge, and Parquet/CSV storage.
- Data quality checks for required fields, duplicates, monotonic timestamps, OHLC validity, nonpositive prices, negative volume, gaps, and incomplete candles.
- Deterministic indicator helpers (SMA, EMA, RSI, ATR, Donchian channels) and causal pivot detection.
- Unique seeded strategy configuration generation (EMA crossover, RSI reversal, Donchian breakout).
- Conservative event-style single-position backtest, costs, equity/drawdown and trade metrics.
- Chronological in-sample/holdout evaluation, rolling walk-forward utility, trade bootstrap, and deterministic regime labels.
- Desktop shell with data download/load/validation, campaign execution in a worker thread, results table and CSV export.
- CLI for download, validation and research; unit tests for data quality, indicators, generation, execution assumptions, splits, and bootstrap determinism.

## Incomplete / explicitly out of initial scope
- Futures/funding, trade/order-book ingestion, WebSocket streaming, exchange filters, order-book execution and real/paper order lifecycle.
- Full scope of SMC/ICT definitions, full 16-agent catalogue, vectorized+Numba acceleration, 20,000-campaign performance benchmark, portfolio optimization, GUI chart overlays, report PDF/Excel, advanced PBO/Deflated Sharpe/Reality Check, purged combinatorial CV, and extensive regime/HMM model suite.
- UI performance/resource monitoring and full app-state restoration.
- Multi-asset/multi-timeframe portfolio-level backtesting.

## Test status
- Test suite authored; run locally with `pytest`. Tests use deterministic synthetic fixtures only for expected-value verification. No test result is claimed until run in an environment with dependencies installed.
- Live Binance integration is intentionally not invoked by automated tests; network access and endpoint availability are external.

## Known limitations
- Binance public spot klines only. Downloader will surface API errors; no credentials required.
- Candle-level stop/target ambiguity resolves against the strategy (stop first). No claim of institutional-grade execution fidelity.
- Research candidates are educational/hypothetical and do not imply profitability.

## Launch
`pip install -e '.[desktop,parquet]' && python main.py`
