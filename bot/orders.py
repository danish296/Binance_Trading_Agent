"""Order placement logic — translates validated params into API calls."""

from __future__ import annotations

import logging
from typing import Any, Dict

from .client import BinanceClient
from .validators import OrderParams, OrderType

logger = logging.getLogger("trading_bot")


def _build_api_params(order: OrderParams) -> Dict[str, Any]:
    """Convert an OrderParams dataclass into Binance API request params."""
    params: Dict[str, Any] = {
        "symbol": order.symbol,
        "side": order.side.value,
        "type": order.order_type.value,
        "quantity": order.quantity,
        "newOrderRespType": "RESULT",
    }

    if order.order_type == OrderType.LIMIT:
        params["price"] = order.price
        params["timeInForce"] = order.time_in_force

    elif order.order_type == OrderType.STOP_LIMIT:
        params["stopPrice"] = order.stop_price
        if order.price:
            params["price"] = order.price
        params["timeInForce"] = order.time_in_force

    return params


def place_order(client: BinanceClient, order: OrderParams) -> Dict[str, Any]:
    """Place an order and return the full API response."""
    params = _build_api_params(order)

    logger.info(
        "Placing %s %s order: %s qty=%.6f%s%s",
        order.side.value,
        order.order_type.value,
        order.symbol,
        order.quantity,
        f" price={order.price}" if order.price else "",
        f" stopPrice={order.stop_price}" if order.stop_price else "",
    )

    response = client.place_order(**params)

    logger.info(
        "Order placed -> id=%s status=%s execQty=%s avgPrice=%s",
        response.get("orderId"),
        response.get("status"),
        response.get("executedQty"),
        response.get("avgPrice", "N/A"),
    )

    return response


def format_order_summary(order: OrderParams) -> str:
    """Human-readable request summary."""
    lines = [
        "+--- Order Request ---------------------",
        f"|  Symbol      : {order.symbol}",
        f"|  Side        : {order.side.value}",
        f"|  Type        : {order.order_type.value}",
        f"|  Quantity    : {order.quantity}",
    ]
    if order.price is not None:
        lines.append(f"|  Price       : {order.price}")
    if order.stop_price is not None:
        lines.append(f"|  Stop Price  : {order.stop_price}")
    lines.append("+---------------------------------------")
    return "\n".join(lines)


def format_order_response(resp: Dict[str, Any]) -> str:
    """Human-readable response summary."""
    lines = [
        "+--- Order Response --------------------",
        f"|  Order ID    : {resp.get('orderId')}",
        f"|  Status      : {resp.get('status')}",
        f"|  Symbol      : {resp.get('symbol')}",
        f"|  Side        : {resp.get('side')}",
        f"|  Type        : {resp.get('type')}",
        f"|  Orig Qty    : {resp.get('origQty')}",
        f"|  Executed    : {resp.get('executedQty')}",
        f"|  Avg Price   : {resp.get('avgPrice', 'N/A')}",
        f"|  Time        : {resp.get('updateTime')}",
        "+---------------------------------------",
    ]
    return "\n".join(lines)
