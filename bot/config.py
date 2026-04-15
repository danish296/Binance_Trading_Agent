"""Centralised, environment-driven configuration for the trading bot.

Every tuneable value lives here so the rest of the codebase never reads
os.environ directly. Defaults are safe for the Binance Futures Testnet.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


def _env_int(key: str, default: int = 0) -> int:
    raw = os.getenv(key, "")
    return int(raw) if raw.strip() else default


def _env_float(key: str, default: float = 0.0) -> float:
    raw = os.getenv(key, "")
    return float(raw) if raw.strip() else default


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded once at startup."""

    # API credentials
    api_key: str = field(default_factory=lambda: _env("BINANCE_API_KEY"))
    api_secret: str = field(default_factory=lambda: _env("BINANCE_API_SECRET"))

    # Network
    base_url: str = field(
        default_factory=lambda: _env(
            "BINANCE_BASE_URL", "https://testnet.binancefuture.com"
        )
    )
    timeout: float = field(default_factory=lambda: _env_float("REQUEST_TIMEOUT", 15.0))
    recv_window: int = field(default_factory=lambda: _env_int("RECV_WINDOW", 5000))

    # Retry policy for transient failures
    max_retries: int = field(default_factory=lambda: _env_int("MAX_RETRIES", 3))
    retry_backoff: float = field(
        default_factory=lambda: _env_float("RETRY_BACKOFF_SECS", 0.5)
    )

    # Logging
    log_dir: str = field(default_factory=lambda: _env("LOG_DIR", "logs"))
    log_level: str = field(default_factory=lambda: _env("LOG_LEVEL", "DEBUG"))

    # Trading defaults
    default_symbol: str = field(
        default_factory=lambda: _env("DEFAULT_SYMBOL", "BTCUSDT")
    )

    @property
    def credentials_present(self) -> bool:
        return bool(self.api_key and self.api_secret)


def load_settings() -> Settings:
    """Build a Settings instance from the current environment."""
    return Settings()
