from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP_LIMIT = "STOP_MARKET"


@dataclass(frozen=True)
class OrderParams:
    symbol: str
    side: Side
    order_type: OrderType
    quantity: float
    price: Optional[float] = None
    stop_price: Optional[float] = None
    time_in_force: str = "GTC"


class ValidationError(Exception):
    """Raised when user input fails validation."""


def validate_symbol(raw: str) -> str:
    symbol = raw.strip().upper()
    if not re.match(r"^[A-Z]{2,10}USDT$", symbol):
        raise ValidationError(
            f"Invalid symbol '{raw}'. Expected a USDT-M pair like BTCUSDT or ETHUSDT."
        )
    return symbol


def validate_side(raw: str) -> Side:
    try:
        return Side(raw.strip().upper())
    except ValueError:
        raise ValidationError(f"Invalid side '{raw}'. Must be BUY or SELL.")


def validate_order_type(raw: str) -> OrderType:
    mapping = {
        "MARKET": OrderType.MARKET,
        "LIMIT": OrderType.LIMIT,
        "STOP_LIMIT": OrderType.STOP_LIMIT,
        "STOP-LIMIT": OrderType.STOP_LIMIT,
        "STOP": OrderType.STOP_LIMIT,
    }
    key = raw.strip().upper().replace(" ", "_")
    if key not in mapping:
        raise ValidationError(
            f"Invalid order type '{raw}'. Choose MARKET, LIMIT, or STOP_LIMIT."
        )
    return mapping[key]


def validate_quantity(raw: str) -> float:
    try:
        qty = float(raw)
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid quantity '{raw}'. Must be a positive number.")
    if qty <= 0:
        raise ValidationError("Quantity must be greater than zero.")
    return qty


def validate_price(raw: str | None, required: bool = False) -> float | None:
    if raw is None or raw.strip() == "":
        if required:
            raise ValidationError("Price is required for this order type.")
        return None
    try:
        price = float(raw)
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid price '{raw}'. Must be a positive number.")
    if price <= 0:
        raise ValidationError("Price must be greater than zero.")
    return price


def build_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None = None,
    stop_price: str | None = None,
) -> OrderParams:
    """Validate all raw inputs and return a typed OrderParams."""
    otype = validate_order_type(order_type)

    validated_price = validate_price(
        price, required=otype in (OrderType.LIMIT, OrderType.STOP_LIMIT)
    )
    validated_stop = validate_price(
        stop_price, required=otype == OrderType.STOP_LIMIT
    )

    return OrderParams(
        symbol=validate_symbol(symbol),
        side=validate_side(side),
        order_type=otype,
        quantity=validate_quantity(quantity),
        price=validated_price,
        stop_price=validated_stop,
    )
