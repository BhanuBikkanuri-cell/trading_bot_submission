"""
Binance Futures Testnet REST API client.

Wraps raw HMAC-signed HTTP calls so the rest of the application
never has to deal with authentication, request signing, or rate-limit
headers directly.

Testnet base URL: https://testnet.binancefuture.com
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from decimal import Decimal
from typing import Any, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger("trading_bot.client")

# ── Constants ─────────────────────────────────────────────────────────────────

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds
RECV_WINDOW = 5000  # ms

# ── Retry strategy ────────────────────────────────────────────────────────────

_RETRY_STRATEGY = Retry(
    total=3,
    backoff_factor=0.5,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET", "POST", "DELETE"],
    raise_on_status=False,
)


def _build_session() -> requests.Session:
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=_RETRY_STRATEGY)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


# ── Client class ──────────────────────────────────────────────────────────────

class BinanceFuturesClient:
    """
    Thin authenticated wrapper around Binance USDT-M Futures REST API.

    Parameters
    ----------
    api_key    : Your Binance Futures Testnet API key.
    api_secret : Your Binance Futures Testnet API secret.
    base_url   : Override the base URL (defaults to testnet).
    timeout    : HTTP request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("API key and secret must be non-empty strings.")
        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._session = _build_session()
        self._session.headers.update({"X-MBX-APIKEY": api_key})
        logger.debug("BinanceFuturesClient initialised — base_url=%s", self._base_url)

    # ── Internals ─────────────────────────────────────────────────────────────

    def _sign(self, params: dict[str, Any]) -> dict[str, Any]:
        """Append timestamp + recvWindow, then HMAC-SHA256 signature."""
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW
        query = urlencode(params)
        sig = hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()
        params["signature"] = sig
        return params

    def _get(self, path: str, params: Optional[dict] = None, signed: bool = False) -> Any:
        url = f"{self._base_url}{path}"
        p = dict(params or {})
        if signed:
            p = self._sign(p)
        logger.debug("GET  %s  params=%s", url, {k: v for k, v in p.items() if k != "signature"})
        resp = self._session.get(url, params=p, timeout=self._timeout)
        return self._handle(resp)

    def _post(self, path: str, params: dict[str, Any]) -> Any:
        url = f"{self._base_url}{path}"
        p = self._sign(dict(params))
        logger.debug("POST %s  params=%s", url, {k: v for k, v in p.items() if k != "signature"})
        resp = self._session.post(url, params=p, timeout=self._timeout)
        return self._handle(resp)

    @staticmethod
    def _handle(resp: requests.Response) -> Any:
        logger.debug("Response %s: %s", resp.status_code, resp.text[:500])
        try:
            data = resp.json()
        except ValueError:
            resp.raise_for_status()
            raise RuntimeError(f"Non-JSON response: {resp.text[:200]}")

        if resp.ok:
            return data

        # Binance error structure: {"code": -XXXX, "msg": "..."}
        code = data.get("code", resp.status_code)
        msg = data.get("msg", resp.text)
        raise BinanceAPIError(code=code, message=msg, status_code=resp.status_code)

    # ── Public endpoints ──────────────────────────────────────────────────────

    def ping(self) -> bool:
        """Return True if the API is reachable."""
        try:
            self._get("/fapi/v1/ping")
            return True
        except Exception as exc:
            logger.error("Ping failed: %s", exc)
            return False

    def get_server_time(self) -> int:
        """Return Binance server time in milliseconds."""
        data = self._get("/fapi/v1/time")
        return data["serverTime"]

    def get_exchange_info(self, symbol: Optional[str] = None) -> dict:
        """Fetch exchange trading rules and symbol info."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._get("/fapi/v1/exchangeInfo", params=params)

    def get_symbol_price(self, symbol: str) -> Decimal:
        """Return latest mark price for *symbol*."""
        data = self._get("/fapi/v1/premiumIndex", params={"symbol": symbol})
        return Decimal(data["markPrice"])

    # ── Account endpoints ─────────────────────────────────────────────────────

    def get_account_balance(self) -> list[dict]:
        """Return list of asset balances for the futures account."""
        return self._get("/fapi/v2/balance", signed=True)

    def get_position_risk(self, symbol: Optional[str] = None) -> list[dict]:
        """Return open position details."""
        params: dict = {}
        if symbol:
            params["symbol"] = symbol
        return self._get("/fapi/v2/positionRisk", params=params, signed=True)

    # ── Order endpoints ───────────────────────────────────────────────────────

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: Decimal,
        price: Optional[Decimal] = None,
        stop_price: Optional[Decimal] = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> dict:
        """
        Place a new futures order.

        Mandatory params for each type:
          MARKET      → symbol, side, quantity
          LIMIT       → symbol, side, quantity, price, timeInForce
          STOP_MARKET → symbol, side, quantity, stopPrice
          STOP        → symbol, side, quantity, price, stopPrice
        """
        params: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": str(quantity),
        }

        if order_type in {"LIMIT", "STOP", "TAKE_PROFIT"}:
            params["timeInForce"] = time_in_force
            if price:
                params["price"] = str(price)

        if order_type in {"STOP_MARKET", "STOP", "TAKE_PROFIT", "TAKE_PROFIT_MARKET"}:
            if stop_price:
                params["stopPrice"] = str(stop_price)

        if reduce_only:
            params["reduceOnly"] = "true"

        logger.info(
            "Placing %s %s order — symbol=%s qty=%s price=%s stopPrice=%s",
            side, order_type, symbol, quantity, price, stop_price,
        )
        result = self._post("/fapi/v1/order", params)
        logger.info("Order placed — orderId=%s status=%s", result.get("orderId"), result.get("status"))
        return result

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an open order by ID."""
        return self._post("/fapi/v1/order", {"symbol": symbol, "orderId": order_id})

    def get_open_orders(self, symbol: Optional[str] = None) -> list[dict]:
        """Return all open orders, optionally filtered by symbol."""
        params: dict = {}
        if symbol:
            params["symbol"] = symbol
        return self._get("/fapi/v1/openOrders", params=params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """Fetch details of a specific order."""
        return self._get(
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )


# ── Custom exception ──────────────────────────────────────────────────────────

class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str, status_code: int = 0) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(f"[{code}] {message}")
