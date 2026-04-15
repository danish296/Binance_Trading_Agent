"""Binance Futures Testnet HTTP client with HMAC-SHA256 signing and retry logic."""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

from .config import Settings

logger = logging.getLogger("trading_bot")

RETRYABLE_STATUS_CODES = {500, 502, 503, 504}


class BinanceAPIError(Exception):
    """Wraps HTTP or API-level errors from Binance."""

    def __init__(self, status_code: int, code: int, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"[{status_code}] Binance error {code}: {message}")


class BinanceClient:
    """Reusable wrapper around the Binance Futures Testnet REST API.

    Features:
      - HMAC-SHA256 request signing with automatic server-time sync
      - Configurable retry with exponential backoff on transient failures
      - Typed convenience methods for every endpoint the bot uses
    """

    def __init__(self, settings: Settings):
        if not settings.credentials_present:
            raise ValueError("API key and secret must be provided.")
        self._settings = settings
        self._api_secret = settings.api_secret.encode()
        self._http = httpx.Client(
            base_url=settings.base_url,
            headers={"X-MBX-APIKEY": settings.api_key},
            timeout=settings.timeout,
        )
        self._time_offset = 0
        self._sync_time()

    # ── Time synchronisation ──────────────────────────────────────────

    def _sync_time(self) -> None:
        """Calculate offset between local clock and Binance server clock."""
        try:
            local_ts = int(time.time() * 1000)
            server_ts = self.server_time()
            self._time_offset = server_ts - local_ts
            logger.info("Time sync: server offset = %+d ms", self._time_offset)
        except Exception as exc:
            logger.warning("Time sync failed, using local clock: %s", exc)
            self._time_offset = 0

    # ── Request signing ───────────────────────────────────────────────

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        params["timestamp"] = int(time.time() * 1000) + self._time_offset
        params["recvWindow"] = self._settings.recv_window
        query = urlencode(params)
        sig = hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()
        params["signature"] = sig
        return params

    # ── Core request with retry ───────────────────────────────────────

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = True,
    ) -> Any:
        params = dict(params or {})

        max_attempts = self._settings.max_retries + 1
        backoff = self._settings.retry_backoff

        for attempt in range(1, max_attempts + 1):
            send_params = dict(params)
            if signed:
                send_params = self._sign(send_params)

            logger.debug("-> %s %s params=%s (attempt %d)", method, path, send_params, attempt)

            try:
                resp = self._http.request(method, path, params=send_params)
            except httpx.TimeoutException:
                logger.warning("Timeout on %s %s (attempt %d/%d)", method, path, attempt, max_attempts)
                if attempt == max_attempts:
                    raise
                time.sleep(backoff * (2 ** (attempt - 1)))
                continue
            except httpx.RequestError as exc:
                logger.warning("Network error: %s (attempt %d/%d)", exc, attempt, max_attempts)
                if attempt == max_attempts:
                    raise
                time.sleep(backoff * (2 ** (attempt - 1)))
                continue

            logger.debug("<- %d %s", resp.status_code, resp.text[:500])

            if resp.status_code in RETRYABLE_STATUS_CODES and attempt < max_attempts:
                logger.warning("Server %d, retrying (%d/%d)", resp.status_code, attempt, max_attempts)
                time.sleep(backoff * (2 ** (attempt - 1)))
                continue

            data = resp.json()
            if resp.status_code >= 400:
                raise BinanceAPIError(
                    status_code=resp.status_code,
                    code=data.get("code", -1),
                    message=data.get("msg", resp.text),
                )
            return data

    # ── Public endpoints ──────────────────────────────────────────────

    def server_time(self) -> int:
        data = self._request("GET", "/fapi/v1/time", signed=False)
        return data["serverTime"]

    def exchange_info(self, symbol: str | None = None) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/exchangeInfo", params=params, signed=False)

    def ticker_price(self, symbol: str) -> Dict[str, Any]:
        return self._request(
            "GET", "/fapi/v2/ticker/price", params={"symbol": symbol}, signed=False
        )

    # ── Trading endpoints ─────────────────────────────────────────────

    def place_order(self, **kwargs: Any) -> Dict[str, Any]:
        return self._request("POST", "/fapi/v1/order", params=kwargs)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request(
            "DELETE", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
        )

    def cancel_all_orders(self, symbol: str) -> Dict[str, Any]:
        return self._request(
            "DELETE", "/fapi/v1/allOpenOrders",
            params={"symbol": symbol},
        )

    def get_open_orders(self, symbol: str | None = None) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params)

    def get_all_orders(self, symbol: str, limit: int = 20) -> List[Dict[str, Any]]:
        return self._request(
            "GET", "/fapi/v1/allOrders",
            params={"symbol": symbol, "limit": limit},
        )

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request(
            "GET", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
        )

    # ── Account endpoints ─────────────────────────────────────────────

    def account_info(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v2/account")

    def get_positions(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/fapi/v2/positionRisk")

    # ── Lifecycle ─────────────────────────────────────────────────────

    def close(self) -> None:
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
