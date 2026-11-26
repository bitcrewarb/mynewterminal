from __future__ import annotations

from dataclasses import asdict, dataclass
import pandas as pd

REQUIRED = ("timestamp", "open", "high", "low", "close", "volume")


@dataclass(frozen=True)
class QualityReport:
    rows: int
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    gaps: int
    duplicates: int
    valid: bool

    def to_dict(self):
        return asdict(self)


def validate_ohlcv(frame: pd.DataFrame, interval: str | None = None) -> QualityReport:
    errors: list[str] = []
    warnings: list[str] = []
    missing = [c for c in REQUIRED if c not in frame.columns]
    if missing:
        return QualityReport(len(frame), (f"Missing required columns: {', '.join(missing)}",), (), 0, 0, False)
    if frame.empty:
        return QualityReport(0, ("Dataset is empty",), (), 0, 0, False)
    duplicates = int(frame.timestamp.duplicated().sum())
    if duplicates:
        errors.append(f"{duplicates} duplicate timestamps")
    ts = pd.to_datetime(frame.timestamp, utc=True, errors="coerce")
    if ts.isna().any():
        errors.append(f"{int(ts.isna().sum())} invalid timestamps/timezones")
    if not ts.is_monotonic_increasing:
        errors.append("Timestamps are not sorted ascending")
    numeric = frame[["open", "high", "low", "close", "volume"]].apply(pd.to_numeric, errors="coerce")
    if numeric.isna().any().any():
        errors.append("Non-numeric or missing OHLCV values")
    if (numeric[["open", "high", "low", "close"]] <= 0).any().any():
        errors.append("Zero or negative prices")
    if (numeric.volume < 0).any():
        errors.append("Negative volume")
    bad_ohlc = (numeric.high < numeric[["open", "low", "close"]].max(axis=1)) | \
               (numeric.low > numeric[["open", "high", "close"]].min(axis=1))
    if bad_ohlc.any():
        errors.append(f"{int(bad_ohlc.sum())} invalid OHLC relationships")
    gaps = 0
    if interval and ts.notna().all() and len(ts) > 1:
        delta = pd.Timedelta(interval)
        gaps = int((ts.diff().iloc[1:] > delta).sum())
        if gaps:
            warnings.append(f"{gaps} timestamp gaps detected; no candles were imputed")
    if len(frame) > 1 and (numeric.volume > numeric.volume.quantile(.999) * 100).any():
        warnings.append("Extreme volume outlier; review exchange data and market event")
    return QualityReport(len(frame), tuple(errors), tuple(warnings), gaps, duplicates, not errors)
