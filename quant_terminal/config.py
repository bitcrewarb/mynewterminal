from __future__ import annotations

import logging
import os
from pathlib import Path

APP_DIR = Path(os.environ.get("QUANT_TERMINAL_HOME", Path.home() / ".quant_terminal"))
DATA_DIR = APP_DIR / "market"
LOG_DIR = APP_DIR / "logs"
DB_PATH = APP_DIR / "quant_terminal.sqlite3"
BINANCE_SPOT = "https://api.binance.com/api/v3/klines"
DEFAULT_SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
SUPPORTED_INTERVALS = ("1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "12h", "1d", "1w")


def configure_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=os.environ.get("QUANT_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(LOG_DIR / "application.log", encoding="utf-8")],
    )
