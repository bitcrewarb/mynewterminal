from __future__ import annotations

import logging
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import pandas as pd
import requests

from .config import BINANCE_SPOT, DATA_DIR, SUPPORTED_INTERVALS

log = logging.getLogger(__name__)
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume", "close_time", "quote_volume",
           "trade_count", "taker_buy_base", "taker_buy_quote", "ignore"]


class BinanceKlineDownloader:
    """Public Binance spot kline client. It never silently fabricates missing candles."""

    def __init__(self, base_url: str = BINANCE_SPOT, session: requests.Session | None = None,
                 max_retries: int = 5, timeout: float = 20):
        self.base_url, self.session = base_url, session or requests.Session()
        self.max_retries, self.timeout = max_retries, timeout

    @staticmethod
    def _ms(value: str | datetime | int) -> int:
        if isinstance(value, int):
            return value
        dt = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.astimezone(timezone.utc).timestamp() * 1000)

    def fetch(self, symbol: str, interval: str, start: str | datetime | int,
              end: str | datetime | int, progress: Callable[[int], None] | None = None) -> pd.DataFrame:
        if interval not in SUPPORTED_INTERVALS:
            raise ValueError(f"Unsupported interval: {interval}")
        symbol = symbol.upper().strip()
        start_ms, end_ms = self._ms(start), self._ms(end)
        if end_ms <= start_ms:
            raise ValueError("end must be later than start")
        rows: list[list] = []
        cursor = start_ms
        while cursor < end_ms:
            response = None
            for attempt in range(self.max_retries):
                try:
                    response = self.session.get(self.base_url, params={"symbol": symbol, "interval": interval,
                        "startTime": cursor, "endTime": end_ms - 1, "limit": 1000}, timeout=self.timeout)
                    if response.status_code in (418, 429):
                        wait = min(60, 2 ** attempt)
                        log.warning("Binance rate limited; retrying in %ss", wait)
                        time.sleep(wait)
                        continue
                    response.raise_for_status()
                    break
                except requests.RequestException:
                    if attempt + 1 == self.max_retries:
                        raise
                    time.sleep(min(30, 2 ** attempt) + random.random() * 0.25)
            if response is None:
                raise RuntimeError("No response from Binance")
            page = response.json()
            if not isinstance(page, list):
                raise ValueError(f"Unexpected Binance response: {page}")
            if not page:
                break
            rows.extend(page)
            last_open = int(page[-1][0])
            if last_open < cursor:
                raise RuntimeError("Binance pagination did not advance")
            cursor = last_open + 1
            if progress:
                progress(len(rows))
            if len(page) < 1000:
                break
        frame = pd.DataFrame(rows, columns=COLUMNS)
        if frame.empty:
            return pd.DataFrame(columns=COLUMNS[:6])
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], unit="ms", utc=True)
        for col in COLUMNS[1:]:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
        frame = frame.loc[(frame.timestamp >= pd.to_datetime(start_ms, unit="ms", utc=True)) &
                          (frame.timestamp < pd.to_datetime(end_ms, unit="ms", utc=True))]
        # Do not publish the still-forming candle.
        now = pd.Timestamp.now(tz="UTC")
        frame = frame.loc[frame.close_time < now.timestamp() * 1000]
        return frame.drop_duplicates("timestamp").sort_values("timestamp").reset_index(drop=True)


def save_market_data(frame: pd.DataFrame, symbol: str, interval: str, directory: Path = DATA_DIR) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{symbol.upper()}_{interval}.parquet"
    clean = frame.copy()
    if path.exists():
        try:
            old = pd.read_parquet(path)
        except (ImportError, ValueError):
            old = pd.read_csv(path.with_suffix(".csv"), parse_dates=["timestamp"])
        clean = pd.concat([old, clean], ignore_index=True).drop_duplicates("timestamp", keep="last")
    clean = clean.sort_values("timestamp").reset_index(drop=True)
    try:
        clean.to_parquet(path, index=False)
        return path
    except (ImportError, ValueError):
        csv_path = path.with_suffix(".csv")
        clean.to_csv(csv_path, index=False)
        return csv_path


def load_market_data(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, parse_dates=["timestamp"])
