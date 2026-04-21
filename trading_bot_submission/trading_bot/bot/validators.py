"""
Input validation for trading bot CLI parameters.
Raises ValueError with a clear human-readable message on bad input.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP", "TAKE_PROFIT", "TAKE_PROFIT_MARKET"}


# ── Symbol ────────────────────────────────────────────────────────────────────

def validate_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if not s.isalpha() or len(s) < 5:
        raise ValueError(
            f"Invalid symbol '{symbol}'. "
            "Expected a futures pair like BTCUSDT, ETHUSDT, etc."
        )
    return s


# ── Side ─────────────────────────────────────────────────────────────────────

def validate_side(side: str) -> str:
    s = side.strip().upper()
    if s not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return s


# ── Order type ───────────────────────────────────────────────────────────────

def validate_order_type(order_type: str) -> str:
    t = order_type.strip().upper()
    if t not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Supported: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return t


# ── Quantity ─────────────────────────────────────────────────────────────────

def validate_quantity(quantity: str | float) -> Decimal:
    try:
        q = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Invalid quantity '{quantity}'. Must be a positive number.")
    if q <= 0:
        raise ValueError(f"Quantity must be greater than zero, got {q}.")
    return q


# ── Price ────────────────────────────────────────────────────────────────────

def validate_price(price: Optional[str | float], order_type: str) -> Optional[Decimal]:
    """
    Price is required for LIMIT and STOP orders.
    Returns None for MARKET / STOP_MARKET orders when price is not supplied.
    """
    needs_price = order_type in {"LIMIT", "STOP", "TAKE_PROFIT"}

    if price is None or str(price).strip() == "":
        if needs_price:
            raise ValueError(
                f"Price is required for {order_type} orders. "
                "Provide --price <value>."
            )
        return None

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Invalid price '{price}'. Must be a positive number.")
    if p <= 0:
        raise ValueError(f"Price must be greater than zero, got {p}.")
    return p


# ── Stop price (for STOP_MARKET / STOP / TAKE_PROFIT_MARKET) ─────────────────

def validate_stop_price(stop_price: Optional[str | float], order_type: str) -> Optional[Decimal]:
    needs_stop = order_type in {"STOP_MARKET", "STOP", "TAKE_PROFIT", "TAKE_PROFIT_MARKET"}

    if stop_price is None or str(stop_price).strip() == "":
        if needs_stop:
            raise ValueError(
                f"Stop price is required for {order_type} orders. "
                "Provide --stop-price <value>."
            )
        return None

    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Invalid stop price '{stop_price}'. Must be a positive number.")
    if sp <= 0:
        raise ValueError(f"Stop price must be greater than zero, got {sp}.")
    return sp
