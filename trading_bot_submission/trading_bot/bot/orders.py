"""
Order placement logic.

This module sits between the CLI layer and the raw API client.
It handles validation, calls the client, and returns a structured
OrderResult that the CLI can print uniformly.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .client import BinanceFuturesClient, BinanceAPIError
from .validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
)

logger = logging.getLogger("trading_bot.orders")


# ── Result dataclass ──────────────────────────────────────────────────────────

@dataclass
class OrderResult:
    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    quantity: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    stop_price: Optional[str] = None
    time_in_force: Optional[str] = None
    raw_response: dict = field(default_factory=dict)
    error_message: Optional[str] = None
    error_code: Optional[int] = None

    # ── Display helpers ───────────────────────────────────────────────────────

    def summary(self) -> str:
        if not self.success:
            return (
                f"  ✘  Order FAILED\n"
                f"     Code    : {self.error_code}\n"
                f"     Reason  : {self.error_message}"
            )
        lines = [
            "  ✔  Order ACCEPTED",
            f"     Order ID      : {self.order_id}",
            f"     Symbol        : {self.symbol}",
            f"     Side          : {self.side}",
            f"     Type          : {self.order_type}",
            f"     Status        : {self.status}",
            f"     Quantity      : {self.quantity}",
            f"     Executed Qty  : {self.executed_qty}",
        ]
        if self.avg_price and self.avg_price not in ("0", "0.00000000"):
            lines.append(f"     Avg Price     : {self.avg_price}")
        if self.price and self.price not in ("0", "0.00000000"):
            lines.append(f"     Limit Price   : {self.price}")
        if self.stop_price and self.stop_price not in ("0", "0.00000000"):
            lines.append(f"     Stop Price    : {self.stop_price}")
        if self.time_in_force:
            lines.append(f"     Time-in-Force : {self.time_in_force}")
        return "\n".join(lines)


# ── Order service ─────────────────────────────────────────────────────────────

class OrderService:
    """High-level order operations on top of BinanceFuturesClient."""

    def __init__(self, client: BinanceFuturesClient) -> None:
        self._client = client

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_response(raw: dict) -> OrderResult:
        return OrderResult(
            success=True,
            order_id=raw.get("orderId"),
            client_order_id=raw.get("clientOrderId"),
            symbol=raw.get("symbol"),
            side=raw.get("side"),
            order_type=raw.get("type"),
            status=raw.get("status"),
            quantity=raw.get("origQty"),
            executed_qty=raw.get("executedQty"),
            avg_price=raw.get("avgPrice"),
            price=raw.get("price"),
            stop_price=raw.get("stopPrice"),
            time_in_force=raw.get("timeInForce"),
            raw_response=raw,
        )

    # ── Place market order ────────────────────────────────────────────────────

    def place_market_order(
        self,
        symbol: str,
        side: str,
        quantity: str | float,
        reduce_only: bool = False,
    ) -> OrderResult:
        sym = validate_symbol(symbol)
        s = validate_side(side)
        qty = validate_quantity(quantity)

        logger.info("Market order request — sym=%s side=%s qty=%s", sym, s, qty)
        try:
            raw = self._client.place_order(
                symbol=sym,
                side=s,
                order_type="MARKET",
                quantity=qty,
                reduce_only=reduce_only,
            )
            return self._parse_response(raw)
        except BinanceAPIError as exc:
            logger.error("Market order failed — code=%s msg=%s", exc.code, exc.message)
            return OrderResult(success=False, error_message=exc.message, error_code=exc.code)
        except Exception as exc:
            logger.exception("Unexpected error during market order")
            return OrderResult(success=False, error_message=str(exc))

    # ── Place limit order ─────────────────────────────────────────────────────

    def place_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: str | float,
        price: str | float,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> OrderResult:
        sym = validate_symbol(symbol)
        s = validate_side(side)
        qty = validate_quantity(quantity)
        prc = validate_price(price, "LIMIT")

        logger.info(
            "Limit order request — sym=%s side=%s qty=%s price=%s tif=%s",
            sym, s, qty, prc, time_in_force,
        )
        try:
            raw = self._client.place_order(
                symbol=sym,
                side=s,
                order_type="LIMIT",
                quantity=qty,
                price=prc,
                time_in_force=time_in_force,
                reduce_only=reduce_only,
            )
            return self._parse_response(raw)
        except BinanceAPIError as exc:
            logger.error("Limit order failed — code=%s msg=%s", exc.code, exc.message)
            return OrderResult(success=False, error_message=exc.message, error_code=exc.code)
        except Exception as exc:
            logger.exception("Unexpected error during limit order")
            return OrderResult(success=False, error_message=str(exc))

    # ── BONUS: Place stop-limit order ─────────────────────────────────────────

    def place_stop_order(
        self,
        symbol: str,
        side: str,
        quantity: str | float,
        price: str | float,
        stop_price: str | float,
        order_type: str = "STOP",
        reduce_only: bool = False,
    ) -> OrderResult:
        """
        Bonus order type — STOP (stop-limit) or STOP_MARKET.
        """
        sym = validate_symbol(symbol)
        s = validate_side(side)
        ot = validate_order_type(order_type)
        qty = validate_quantity(quantity)
        prc = validate_price(price, ot)
        sp = validate_stop_price(stop_price, ot)

        logger.info(
            "Stop order request — sym=%s side=%s type=%s qty=%s price=%s stopPrice=%s",
            sym, s, ot, qty, prc, sp,
        )
        try:
            raw = self._client.place_order(
                symbol=sym,
                side=s,
                order_type=ot,
                quantity=qty,
                price=prc,
                stop_price=sp,
                reduce_only=reduce_only,
            )
            return self._parse_response(raw)
        except BinanceAPIError as exc:
            logger.error("Stop order failed — code=%s msg=%s", exc.code, exc.message)
            return OrderResult(success=False, error_message=exc.message, error_code=exc.code)
        except Exception as exc:
            logger.exception("Unexpected error during stop order")
            return OrderResult(success=False, error_message=str(exc))

    # ── Generic dispatcher ────────────────────────────────────────────────────

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str | float,
        price: Optional[str | float] = None,
        stop_price: Optional[str | float] = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> OrderResult:
        """
        Unified entry point — dispatches to the appropriate method
        based on *order_type*.
        """
        ot = validate_order_type(order_type)

        if ot == "MARKET":
            return self.place_market_order(symbol, side, quantity, reduce_only)
        elif ot == "LIMIT":
            return self.place_limit_order(symbol, side, quantity, price, time_in_force, reduce_only)
        elif ot in {"STOP", "STOP_MARKET", "TAKE_PROFIT", "TAKE_PROFIT_MARKET"}:
            return self.place_stop_order(symbol, side, quantity, price, stop_price, ot, reduce_only)
        else:
            return OrderResult(
                success=False,
                error_message=f"Order type '{ot}' is not yet implemented.",
            )
