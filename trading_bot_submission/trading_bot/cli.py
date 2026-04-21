#!/usr/bin/env python3
"""
cli.py — Command-line interface for the Binance Futures Testnet trading bot.

Usage examples:
  # Market BUY
  python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

  # Limit SELL
  python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3200

  # Stop-limit BUY (bonus)
  python cli.py order --symbol BTCUSDT --side BUY --type STOP --quantity 0.01 --price 68000 --stop-price 67500

  # Check account balance
  python cli.py balance

  # View open orders
  python cli.py open-orders --symbol BTCUSDT

  # View current mark price
  python cli.py price --symbol BTCUSDT

Set your API credentials via environment variables:
  export BINANCE_API_KEY="your_key"
  export BINANCE_API_SECRET="your_secret"

Or pass them explicitly:
  python cli.py --api-key KEY --api-secret SECRET order ...
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from decimal import Decimal
from typing import Optional

from bot import (
    BinanceFuturesClient,
    OrderService,
    setup_logging,
)
from bot.validators import validate_symbol, validate_side, validate_order_type

# ── Helpers ───────────────────────────────────────────────────────────────────

BANNER = """
╔══════════════════════════════════════════════════════╗
║      Binance Futures Testnet — Trading Bot CLI       ║
╚══════════════════════════════════════════════════════╝
"""

SEP = "─" * 56


def _sep() -> None:
    print(SEP)


def _banner() -> None:
    print(BANNER)


def _print_balance(balances: list[dict]) -> None:
    _sep()
    print(f"{'Asset':<12}{'Wallet Bal':>18}{'Available':>18}")
    _sep()
    for b in balances:
        wb = float(b.get("balance", 0))
        ab = float(b.get("availableBalance", 0))
        if wb == 0 and ab == 0:
            continue
        print(f"{b['asset']:<12}{wb:>18.4f}{ab:>18.4f}")
    _sep()


def _print_positions(positions: list[dict]) -> None:
    active = [p for p in positions if float(p.get("positionAmt", 0)) != 0]
    if not active:
        print("  No open positions.")
        return
    _sep()
    print(f"{'Symbol':<12}{'Side':<8}{'Amt':>12}{'Entry':>14}{'PnL':>14}")
    _sep()
    for p in active:
        amt = float(p["positionAmt"])
        side = "LONG" if amt > 0 else "SHORT"
        print(
            f"{p['symbol']:<12}{side:<8}{amt:>12.4f}"
            f"{float(p['entryPrice']):>14.2f}{float(p['unRealizedProfit']):>14.4f}"
        )
    _sep()


def _print_open_orders(orders: list[dict]) -> None:
    if not orders:
        print("  No open orders.")
        return
    _sep()
    print(f"{'OrderId':<14}{'Symbol':<12}{'Side':<6}{'Type':<14}{'Qty':>10}{'Price':>12}")
    _sep()
    for o in orders:
        print(
            f"{o['orderId']:<14}{o['symbol']:<12}{o['side']:<6}"
            f"{o['type']:<14}{float(o['origQty']):>10.4f}{float(o['price']):>12.2f}"
        )
    _sep()


# ── Command handlers ──────────────────────────────────────────────────────────

def cmd_order(args: argparse.Namespace, service: OrderService) -> int:
    """Handle the 'order' sub-command."""
    print(f"\n  Order Request")
    _sep()
    print(f"  Symbol     : {args.symbol.upper()}")
    print(f"  Side       : {args.side.upper()}")
    print(f"  Type       : {args.type.upper()}")
    print(f"  Quantity   : {args.quantity}")
    if args.price:
        print(f"  Price      : {args.price}")
    if args.stop_price:
        print(f"  Stop Price : {args.stop_price}")
    _sep()

    result = service.place_order(
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.quantity,
        price=args.price,
        stop_price=args.stop_price,
        time_in_force=args.tif,
        reduce_only=args.reduce_only,
    )

    print("\n  Order Response")
    print(result.summary())
    print()
    return 0 if result.success else 1


def cmd_balance(args: argparse.Namespace, client: BinanceFuturesClient) -> int:
    print("\n  Account Balance")
    balances = client.get_account_balance()
    _print_balance(balances)
    return 0


def cmd_positions(args: argparse.Namespace, client: BinanceFuturesClient) -> int:
    sym = args.symbol.upper() if args.symbol else None
    print(f"\n  Open Positions{' — ' + sym if sym else ''}")
    positions = client.get_position_risk(sym)
    _print_positions(positions)
    return 0


def cmd_open_orders(args: argparse.Namespace, client: BinanceFuturesClient) -> int:
    sym = args.symbol.upper() if args.symbol else None
    print(f"\n  Open Orders{' — ' + sym if sym else ''}")
    orders = client.get_open_orders(sym)
    _print_open_orders(orders)
    return 0


def cmd_price(args: argparse.Namespace, client: BinanceFuturesClient) -> int:
    sym = args.symbol.upper()
    price = client.get_symbol_price(sym)
    print(f"\n  {sym}  Mark Price: {price}")
    return 0


def cmd_ping(args: argparse.Namespace, client: BinanceFuturesClient) -> int:
    ok = client.ping()
    if ok:
        ts = client.get_server_time()
        print(f"\n  ✔  Binance Futures Testnet reachable. Server time: {ts}")
    else:
        print("\n  ✘  Could not reach Binance Futures Testnet.")
    return 0 if ok else 1


# ── Argument parser ───────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description=textwrap.dedent("""\
            Binance Futures Testnet — Trading Bot CLI
            
            Credentials can be supplied via env vars:
              BINANCE_API_KEY, BINANCE_API_SECRET
            or with --api-key / --api-secret flags.
        """),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Global flags
    parser.add_argument("--api-key", default=os.getenv("BINANCE_API_KEY", ""), help="Binance API key")
    parser.add_argument("--api-secret", default=os.getenv("BINANCE_API_SECRET", ""), help="Binance API secret")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    parser.add_argument("--no-banner", action="store_true", help="Suppress startup banner")

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # ── order ─────────────────────────────────────────────────────────────────
    p_order = sub.add_parser("order", help="Place a futures order")
    p_order.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    p_order.add_argument(
        "--side", required=True, choices=["BUY", "SELL", "buy", "sell"],
        help="BUY or SELL"
    )
    p_order.add_argument(
        "--type", required=True,
        choices=["MARKET", "LIMIT", "STOP", "STOP_MARKET", "TAKE_PROFIT", "TAKE_PROFIT_MARKET",
                 "market", "limit", "stop", "stop_market"],
        metavar="TYPE",
        help="Order type: MARKET | LIMIT | STOP | STOP_MARKET | TAKE_PROFIT | TAKE_PROFIT_MARKET",
    )
    p_order.add_argument("--quantity", required=True, type=float, help="Order quantity")
    p_order.add_argument("--price", type=float, default=None, help="Limit price (required for LIMIT/STOP)")
    p_order.add_argument("--stop-price", type=float, default=None, dest="stop_price",
                         help="Trigger price (required for STOP / STOP_MARKET)")
    p_order.add_argument("--tif", default="GTC", choices=["GTC", "IOC", "FOK"],
                         help="Time-in-force for LIMIT orders (default: GTC)")
    p_order.add_argument("--reduce-only", action="store_true", dest="reduce_only",
                         help="Reduce-only flag (closes existing position)")

    # ── balance ───────────────────────────────────────────────────────────────
    sub.add_parser("balance", help="Show account balances")

    # ── positions ─────────────────────────────────────────────────────────────
    p_pos = sub.add_parser("positions", help="Show open positions")
    p_pos.add_argument("--symbol", default=None, help="Filter by symbol")

    # ── open-orders ───────────────────────────────────────────────────────────
    p_oo = sub.add_parser("open-orders", help="List open orders")
    p_oo.add_argument("--symbol", default=None, help="Filter by symbol")

    # ── price ─────────────────────────────────────────────────────────────────
    p_price = sub.add_parser("price", help="Get current mark price")
    p_price.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")

    # ── ping ──────────────────────────────────────────────────────────────────
    sub.add_parser("ping", help="Check API connectivity")

    return parser


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    logger = setup_logging(args.log_level)

    if not args.no_banner:
        _banner()

    # Validate credentials
    if not args.api_key or not args.api_secret:
        print(
            "ERROR: API credentials not set.\n"
            "Set BINANCE_API_KEY and BINANCE_API_SECRET environment variables,\n"
            "or pass --api-key and --api-secret flags.",
            file=sys.stderr,
        )
        return 1

    # Build client and service
    try:
        client = BinanceFuturesClient(
            api_key=args.api_key,
            api_secret=args.api_secret,
        )
        service = OrderService(client)
    except Exception as exc:
        logger.error("Failed to initialise client: %s", exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    # Dispatch command
    try:
        if args.command == "order":
            return cmd_order(args, service)
        elif args.command == "balance":
            return cmd_balance(args, client)
        elif args.command == "positions":
            return cmd_positions(args, client)
        elif args.command == "open-orders":
            return cmd_open_orders(args, client)
        elif args.command == "price":
            return cmd_price(args, client)
        elif args.command == "ping":
            return cmd_ping(args, client)
        else:
            parser.print_help()
            return 1
    except KeyboardInterrupt:
        print("\nInterrupted.")
        return 130
    except Exception as exc:
        logger.exception("Unhandled exception in command '%s'", args.command)
        print(f"\nERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
