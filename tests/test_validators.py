"""Unit tests for the input validation layer."""

import pytest

from bot.validators import (
    OrderType,
    Side,
    ValidationError,
    build_order_params,
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)


# ── Symbol validation ─────────────────────────────────────────────────


class TestValidateSymbol:
    def test_valid_uppercase(self):
        assert validate_symbol("BTCUSDT") == "BTCUSDT"

    def test_valid_lowercase_normalised(self):
        assert validate_symbol("ethusdt") == "ETHUSDT"

    def test_valid_with_whitespace(self):
        assert validate_symbol("  solusdt  ") == "SOLUSDT"

    def test_rejects_non_usdt_pair(self):
        with pytest.raises(ValidationError, match="USDT-M pair"):
            validate_symbol("BTCETH")

    def test_rejects_empty(self):
        with pytest.raises(ValidationError):
            validate_symbol("")

    def test_rejects_single_char(self):
        with pytest.raises(ValidationError):
            validate_symbol("X")

    def test_rejects_numeric_prefix(self):
        with pytest.raises(ValidationError):
            validate_symbol("123USDT")


# ── Side validation ───────────────────────────────────────────────────


class TestValidateSide:
    def test_buy(self):
        assert validate_side("BUY") == Side.BUY

    def test_sell_lowercase(self):
        assert validate_side("sell") == Side.SELL

    def test_rejects_invalid(self):
        with pytest.raises(ValidationError, match="BUY or SELL"):
            validate_side("HOLD")


# ── Order type validation ────────────────────────────────────────────


class TestValidateOrderType:
    def test_market(self):
        assert validate_order_type("MARKET") == OrderType.MARKET

    def test_limit(self):
        assert validate_order_type("LIMIT") == OrderType.LIMIT

    def test_stop_limit_alias(self):
        assert validate_order_type("STOP_LIMIT") == OrderType.STOP_LIMIT
        assert validate_order_type("STOP-LIMIT") == OrderType.STOP_LIMIT
        assert validate_order_type("STOP") == OrderType.STOP_LIMIT

    def test_rejects_invalid(self):
        with pytest.raises(ValidationError):
            validate_order_type("FOK")


# ── Quantity validation ──────────────────────────────────────────────


class TestValidateQuantity:
    def test_valid_float(self):
        assert validate_quantity("0.001") == 0.001

    def test_valid_integer(self):
        assert validate_quantity("5") == 5.0

    def test_rejects_zero(self):
        with pytest.raises(ValidationError, match="greater than zero"):
            validate_quantity("0")

    def test_rejects_negative(self):
        with pytest.raises(ValidationError, match="greater than zero"):
            validate_quantity("-1")

    def test_rejects_non_numeric(self):
        with pytest.raises(ValidationError, match="positive number"):
            validate_quantity("abc")


# ── Price validation ─────────────────────────────────────────────────


class TestValidatePrice:
    def test_none_when_not_required(self):
        assert validate_price(None, required=False) is None

    def test_none_raises_when_required(self):
        with pytest.raises(ValidationError, match="required"):
            validate_price(None, required=True)

    def test_valid_price(self):
        assert validate_price("3500.50") == 3500.50

    def test_rejects_zero(self):
        with pytest.raises(ValidationError, match="greater than zero"):
            validate_price("0", required=True)

    def test_rejects_negative(self):
        with pytest.raises(ValidationError):
            validate_price("-100")


# ── build_order_params integration ───────────────────────────────────


class TestBuildOrderParams:
    def test_market_order(self):
        p = build_order_params("btcusdt", "buy", "market", "0.001")
        assert p.symbol == "BTCUSDT"
        assert p.side == Side.BUY
        assert p.order_type == OrderType.MARKET
        assert p.quantity == 0.001
        assert p.price is None

    def test_limit_order_requires_price(self):
        with pytest.raises(ValidationError, match="required"):
            build_order_params("BTCUSDT", "SELL", "LIMIT", "1")

    def test_limit_order_with_price(self):
        p = build_order_params("ETHUSDT", "SELL", "LIMIT", "0.5", "3500")
        assert p.price == 3500.0
        assert p.order_type == OrderType.LIMIT

    def test_stop_limit_requires_both_prices(self):
        with pytest.raises(ValidationError):
            build_order_params("BTCUSDT", "BUY", "STOP_LIMIT", "1", "80000")

    def test_stop_limit_complete(self):
        p = build_order_params("BTCUSDT", "SELL", "STOP_LIMIT", "0.01", "79000", "78500")
        assert p.price == 79000.0
        assert p.stop_price == 78500.0
        assert p.order_type == OrderType.STOP_LIMIT
