import os
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import Header, HTTPException

CART_SERVICE_URL = os.getenv("CART_SERVICE_URL", "http://localhost:8002").rstrip("/")


async def get_cart_from_cart_service(
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
) -> dict:
    headers = {}
    if x_user_id:
        headers["X-User-Id"] = x_user_id
    if x_session_id:
        headers["X-Session-Id"] = x_session_id

    request = Request(f"{CART_SERVICE_URL}/api/v1/cart", headers=headers, method="GET")
    try:
        with urlopen(request, timeout=5) as response:  # nosec - URL is configured service-to-service endpoint.
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8")
        raise HTTPException(status_code=exc.code, detail=detail) from exc
    except (URLError, TimeoutError) as exc:
        raise HTTPException(status_code=502, detail=f"Unable to reach cart service: {exc}") from exc


async def clear_cart_after_order(
    x_user_id: str | None = None,
    x_session_id: str | None = None,
) -> bool:
    """Called by checkout-service after a successful order placement to clear the cart.
    Best-effort — never raises; a failed clear is non-fatal to the order."""
    import logging
    logger = logging.getLogger("checkout-service.cart-client")
    headers = {"Content-Length": "0"}
    if x_user_id:
        headers["X-User-Id"] = x_user_id
    if x_session_id:
        headers["X-Session-Id"] = x_session_id
    try:
        req = Request(f"{CART_SERVICE_URL}/api/v1/cart", headers=headers, method="DELETE")
        with urlopen(req, timeout=5) as response:  # nosec
            logger.info("cart cleared after order placement (status=%s)", response.status)
            return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("cart clear after order failed (non-fatal): %s", exc)
        return False