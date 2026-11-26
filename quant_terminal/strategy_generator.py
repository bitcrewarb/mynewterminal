from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import itertools
import json
import random
from typing import Iterator


@dataclass(frozen=True)
class StrategyConfig:
    family: str
    direction: str
    fast: int = 0
    slow: int = 0
    threshold: int = 0
    channel: int = 0
    stop_atr: float = 2.0
    target_atr: float = 3.0

    @property
    def config_hash(self) -> str:
        raw = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode()).hexdigest()


def generate_strategies(count: int, seed: int = 1, exhaustive: bool = False) -> list[StrategyConfig]:
    if count < 0:
        raise ValueError("count must be non-negative")
    space = []
    for direction, stop, target in itertools.product(("long", "short"), (1.5, 2.0, 2.5), (2.0, 3.0, 4.0)):
        space.extend([
            StrategyConfig("ema_cross", direction, fast=f, slow=s, stop_atr=stop, target_atr=target)
            for f, s in ((5, 20), (8, 34), (12, 48), (20, 100)) if f < s])
        space.extend([StrategyConfig("rsi_reversal", direction, threshold=t, stop_atr=stop, target_atr=target)
                      for t in (20, 25, 30, 70, 75, 80)])
        space.extend([StrategyConfig("donchian_breakout", direction, channel=n, stop_atr=stop, target_atr=target)
                      for n in (10, 20, 40, 55)])
    # Stable deduplication and seeded ordering, with hash as the canonical identity.
    unique = {item.config_hash: item for item in space}
    candidates = list(unique.values())
    random.Random(seed).shuffle(candidates)
    if count > len(candidates):
        raise ValueError(f"Requested {count} unique configs but grammar contains {len(candidates)}")
    return candidates if exhaustive and count >= len(candidates) else candidates[:count]


def configuration_count() -> int:
    return len(generate_strategies(9999, seed=0))
