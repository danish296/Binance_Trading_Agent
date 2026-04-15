"""Unit tests for order building and formatting."""

from bot.orders import _build_api_params, format_order_response, format_order_summary
from bot.validators import OrderParams, OrderType, Side


class TestBuildApiParams:
    def test_market_order_params(self):
        order = OrderParams(
            symbol="BTCUSDT", side=Side.BUY,
            order_type=OrderType.MARKET, quantity=0.001,
        )
        params = _build_api_params(order)
        assert params["symbol"] == "BTCUSDT"
        assert params["side"] == "BUY"
        assert params["type"] == "MARKET"
        assert params["quantity"] == 0.001
        assert params["newOrderRespType"] == "RESULT"
        assert "price" not in params
        assert "timeInForce" not in params

    def test_limit_order_includes_price_and_tif(self):
        order = OrderParams(
            symbol="ETHUSDT", side=Side.SELL,
            order_type=OrderType.LIMIT, quantity=0.5, price=3500.0,
        )
        params = _build_api_params(order)
        assert params["price"] == 3500.0
        assert params["timeInForce"] == "GTC"

    def test_stop_market_includes_stop_price(self):
        order = OrderParams(
            symbol="BTCUSDT", side=Side.SELL,
            order_type=OrderType.STOP_LIMIT, quantity=0.01,
            price=79000.0, stop_price=78500.0,
        )
        params = _build_api_params(order)
        assert params["stopPrice"] == 78500.0
        assert params["price"] == 79000.0
        assert params["timeInForce"] == "GTC"


class TestFormatOrderSummary:
    def test_market_summary_contains_fields(self):
        order = OrderParams(
            symbol="BTCUSDT", side=Side.BUY,
            order_type=OrderType.MARKET, quantity=0.001,
        )
        text = format_order_summary(order)
        assert "BTCUSDT" in text
        assert "BUY" in text
        assert "MARKET" in text
        assert "0.001" in text

    def test_limit_summary_shows_price(self):
        order = OrderParams(
            symbol="ETHUSDT", side=Side.SELL,
            order_type=OrderType.LIMIT, quantity=0.5, price=3500.0,
        )
        text = format_order_summary(order)
        assert "3500.0" in text
        assert "Price" in text


class TestFormatOrderResponse:
    def test_response_contains_key_fields(self):
        resp = {
            "orderId": 123456,
            "status": "FILLED",
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "origQty": "0.001",
            "executedQty": "0.001",
            "avgPrice": "73960.0",
            "updateTime": 1700000000000,
        }
        text = format_order_response(resp)
        assert "123456" in text
        assert "FILLED" in text
        assert "73960.0" in text
