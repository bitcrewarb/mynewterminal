from __future__ import annotations

import argparse
import json
from pathlib import Path

from .data_quality import validate_ohlcv
from .market_data import BinanceKlineDownloader, load_market_data, save_market_data
from .strategy_generator import generate_strategies
from .validation import evaluate_campaign


def main():
    parser = argparse.ArgumentParser(prog="quant-terminal")
    sub = parser.add_subparsers(dest="command", required=True)
    download = sub.add_parser("download")
    download.add_argument("--symbol", default="BTCUSDT")
    download.add_argument("--interval", default="1h")
    download.add_argument("--start", required=True)
    download.add_argument("--end", required=True)
    validate = sub.add_parser("validate")
    validate.add_argument("path")
    research = sub.add_parser("research")
    research.add_argument("path")
    research.add_argument("--count", type=int, default=100)
    research.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    if args.command == "download":
        frame = BinanceKlineDownloader().fetch(args.symbol, args.interval, args.start, args.end)
        path = save_market_data(frame, args.symbol, args.interval)
        print(f"Saved {len(frame)} candles: {path}")
    elif args.command == "validate":
        frame = load_market_data(args.path)
        print(json.dumps(validate_ohlcv(frame).to_dict(), indent=2, default=str))
    else:
        frame = load_market_data(args.path)
        report = validate_ohlcv(frame)
        if not report.valid:
            raise SystemExit(f"Dataset invalid: {report.errors}")
        configs = generate_strategies(args.count, args.seed)
        results = evaluate_campaign(frame, configs, seed=args.seed)
        out = Path("research_results.json")
        out.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
        print(f"Evaluated {len(results)} candidates; output: {out.resolve()}")

if __name__ == "__main__":
    main()
