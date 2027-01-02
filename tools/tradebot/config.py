"""YAML configuration for the autonomous tick collector."""
from __future__ import annotations

import os
import secrets
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml

DEFAULT_DATA_DIR = Path.home() / "energy-desk-data" / "trades"
CONFIG_FILENAME = "config.yml"


@dataclass
class TickerSpec:
    symbol: str
    venue: str = "coinbase"
    lookback_days: int = 365
    enabled: bool = True

    def normalized(self) -> "TickerSpec":
        return TickerSpec(
            symbol=self.symbol.strip().upper(),
            venue=self.venue.strip().lower(),
            lookback_days=max(1, int(self.lookback_days)),
            enabled=bool(self.enabled),
        )


@dataclass
class BotConfig:
    data_dir: str = str(DEFAULT_DATA_DIR)
    rate_limit_rps: float = 7.5
    flush_interval_sec: float = 15.0
    flush_batch_size: int = 2000
    backfill_flush_trades: int = 40000
    compact_interval_sec: float = 900.0
    config_reload_sec: float = 30.0
    tickers: List[TickerSpec] = field(
        default_factory=lambda: [TickerSpec(symbol="BTC-USD", venue="coinbase", lookback_days=365, enabled=True)]
    )

    @property
    def data_path(self) -> Path:
        return Path(self.data_dir).expanduser().resolve()

    @property
    def config_path(self) -> Path:
        return self.data_path / CONFIG_FILENAME

    def to_dict(self) -> dict:
        return {
            "data_dir": str(self.data_path),
            "rate_limit_rps": float(self.rate_limit_rps),
            "flush_interval_sec": float(self.flush_interval_sec),
            "flush_batch_size": int(self.flush_batch_size),
            "backfill_flush_trades": int(self.backfill_flush_trades),
            "compact_interval_sec": float(self.compact_interval_sec),
            "config_reload_sec": float(self.config_reload_sec),
            "tickers": [asdict(t.normalized()) for t in self.tickers],
        }


def load_config(data_dir: Optional[Path] = None, create_default: bool = True) -> BotConfig:
    """Load config.yml from data_dir, creating a sensible BTC-USD 365-day default if absent."""
    root = (Path(data_dir).expanduser() if data_dir else DEFAULT_DATA_DIR).resolve()
    cfg_path = root / CONFIG_FILENAME
    if not cfg_path.exists():
        cfg = BotConfig(data_dir=str(root))
        if create_default:
            save_config(cfg)
        return cfg

    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    tickers_raw = raw.get("tickers") or []
    tickers = [
        TickerSpec(
            symbol=t["symbol"],
            venue=t.get("venue", "coinbase"),
            lookback_days=int(t.get("lookback_days", 365)),
            enabled=bool(t.get("enabled", True)),
        ).normalized()
        for t in tickers_raw
        if isinstance(t, dict) and t.get("symbol")
    ]
    return BotConfig(
        data_dir=str(root),
        rate_limit_rps=float(raw.get("rate_limit_rps", 7.5)),
        flush_interval_sec=float(raw.get("flush_interval_sec", 15.0)),
        flush_batch_size=int(raw.get("flush_batch_size", 2000)),
        backfill_flush_trades=int(raw.get("backfill_flush_trades", 40000)),
        compact_interval_sec=float(raw.get("compact_interval_sec", 900.0)),
        config_reload_sec=float(raw.get("config_reload_sec", 30.0)),
        tickers=tickers,
    )


def save_config(cfg: BotConfig) -> Path:
    """Atomically write config.yml."""
    cfg.data_path.mkdir(parents=True, exist_ok=True)
    path = cfg.config_path
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}.{secrets.token_hex(4)}")
    text = yaml.safe_dump(cfg.to_dict(), sort_keys=False)
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return path


def upsert_ticker(cfg: BotConfig, symbol: str, venue: str = "coinbase", lookback_days: int = 365, enabled: bool = True) -> BotConfig:
    """Add or update a ticker in config and persist it."""
    spec = TickerSpec(symbol=symbol, venue=venue, lookback_days=lookback_days, enabled=enabled).normalized()
    found = False
    for i, t in enumerate(cfg.tickers):
        if t.venue == spec.venue and t.symbol == spec.symbol:
            cfg.tickers[i] = spec
            found = True
            break
    if not found:
        cfg.tickers.append(spec)
    save_config(cfg)
    return cfg


def remove_ticker(cfg: BotConfig, symbol: str, venue: str = "coinbase") -> bool:
    """Disable or remove a ticker from config (never deletes downloaded Parquet data)."""
    sym = symbol.strip().upper()
    ven = venue.strip().lower()
    before = len(cfg.tickers)
    cfg.tickers = [t for t in cfg.tickers if not (t.venue == ven and t.symbol == sym)]
    if len(cfg.tickers) != before:
        save_config(cfg)
        return True
    return False
