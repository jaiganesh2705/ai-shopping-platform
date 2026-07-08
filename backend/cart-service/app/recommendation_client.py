import json
import logging
import os
from urllib import request as urllib_request


logger = logging.getLogger("cart-service.recommendation-client")


def log_cart_signal(
    product_id: int,
    event_type: str,
    quantity: int,
    x_user_id: str | None,
    x_session_id: str | None,
    cart_subtotal: float | None = None,
) -> None:
    """Best-effort analytics call. Never raises to request handlers."""
    base_url = os.getenv("PRODUCT_SERVICE_URL", "http://product-service").rstrip("/")
    endpoint = f"{base_url}/api/v1/analytics/cart-signal-log"

    # product-service currently expects numeric user_id. For cart-service we preserve
    # identity via session_id when user ID is not numeric.
    identity_session = x_session_id or x_user_id

    payload = {
        "product_id": product_id,
        "event_type": event_type,
        "quantity": quantity,
        "session_id": identity_session,
        "cart_subtotal": cart_subtotal,
    }

    body = json.dumps(payload).encode("utf-8")
    req = urllib_request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib_request.urlopen(req, timeout=1.5):
            return
    except Exception as exc:
        logger.warning("cart signal log failed endpoint=%s error=%s", endpoint, str(exc))
