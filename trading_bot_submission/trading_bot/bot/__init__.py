"""
trading_bot.bot — Binance Futures Testnet trading bot core package.
"""

from .client import BinanceFuturesClient, BinanceAPIError
from .orders import OrderService, OrderResult
from .validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
)
from .logging_config import setup_logging

__all__ = [
    "BinanceFuturesClient",
    "BinanceAPIError",
    "OrderService",
    "OrderResult",
    "validate_symbol",
    "validate_side",
    "validate_order_type",
    "validate_quantity",
    "validate_price",
    "validate_stop_price",
    "setup_logging",
]
