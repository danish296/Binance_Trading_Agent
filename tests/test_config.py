"""Unit tests for configuration loading."""

import os
from unittest.mock import patch

from bot.config import Settings, load_settings


class TestSettings:
    def test_defaults(self):
        with patch.dict(os.environ, {}, clear=True):
            s = Settings()
            assert s.base_url == "https://testnet.binancefuture.com"
            assert s.timeout == 15.0
            assert s.recv_window == 5000
            assert s.max_retries == 3
            assert s.log_dir == "logs"
            assert s.log_level == "DEBUG"
            assert s.default_symbol == "BTCUSDT"

    def test_credentials_present_false_when_empty(self):
        with patch.dict(os.environ, {}, clear=True):
            s = Settings()
            assert s.credentials_present is False

    def test_credentials_present_true(self):
        env = {"BINANCE_API_KEY": "key123", "BINANCE_API_SECRET": "secret456"}
        with patch.dict(os.environ, env, clear=True):
            s = Settings()
            assert s.credentials_present is True
            assert s.api_key == "key123"
            assert s.api_secret == "secret456"

    def test_env_overrides(self):
        env = {
            "BINANCE_BASE_URL": "https://custom.api.com",
            "REQUEST_TIMEOUT": "30",
            "MAX_RETRIES": "5",
            "LOG_LEVEL": "WARNING",
            "DEFAULT_SYMBOL": "ETHUSDT",
        }
        with patch.dict(os.environ, env, clear=True):
            s = Settings()
            assert s.base_url == "https://custom.api.com"
            assert s.timeout == 30.0
            assert s.max_retries == 5
            assert s.log_level == "WARNING"
            assert s.default_symbol == "ETHUSDT"

    def test_load_settings_returns_settings(self):
        with patch.dict(os.environ, {}, clear=True):
            s = load_settings()
            assert isinstance(s, Settings)
