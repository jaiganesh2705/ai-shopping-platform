import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LOYALTY_SERVICE_URL = os.getenv("LOYALTY_SERVICE_URL", "http://localhost:8004").rstrip("/")


def _build_headers(x_user_id: str | None = None, x_session_id: str | None = None) -> dict[str, str]:
    headers: dict[str, str] = {"Accept": "application/json"}
    if x_user_id:
        headers["X-User-Id"] = x_user_id
    if x_session_id:
        headers["X-Session-Id"] = x_session_id
    return headers


def _request_json(
    path: str,
    *,
    method: str,
    payload: dict | None = None,
    x_user_id: str | None = None,
    x_session_id: str | None = None,
) -> tuple[int, dict | None]:
    headers = _build_headers(x_user_id=x_user_id, x_session_id=x_session_id)
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = Request(f"{LOYALTY_SERVICE_URL}{path}", headers=headers, data=body, method=method)
    try:
        with urlopen(request, timeout=5) as response:  # nosec - service URL is internal configuration.
            raw = response.read().decode("utf-8")
            parsed = json.loads(raw) if raw else None
            return response.status, parsed if isinstance(parsed, dict) else None
    except HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8")
            parsed = json.loads(detail) if detail else None
            return exc.code, parsed if isinstance(parsed, dict) else None
        except Exception:  # noqa: BLE001
            return exc.code, None
    except (URLError, TimeoutError):
        return 502, None


async def get_loyalty_profile(
    x_user_id: str | None = None,
    x_session_id: str | None = None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/loyalty/me",
        method="GET",
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload


async def quote_coupon(
    *,
    coupon_code: str,
    cart_id: int,
    subtotal: float,
    shipping_fee: float,
    x_user_id: str | None,
    x_session_id: str | None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/coupon/apply/quote",
        method="POST",
        payload={
            "coupon_code": coupon_code,
            "cart_id": cart_id,
            "subtotal": subtotal,
            "shipping_fee": shipping_fee,
        },
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload


async def lock_coupon(
    *,
    coupon_code: str,
    lock_ref: str,
    idempotency_key: str,
    x_user_id: str | None,
    x_session_id: str | None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/coupon/lock",
        method="POST",
        payload={
            "coupon_code": coupon_code,
            "lock_ref": lock_ref,
            "idempotency_key": idempotency_key,
        },
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload


async def redeem_coupon(
    *,
    coupon_code: str,
    order_id: str,
    discount_amount: float,
    idempotency_key: str,
    x_user_id: str | None,
    x_session_id: str | None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/coupon/redeem",
        method="POST",
        payload={
            "coupon_code": coupon_code,
            "order_id": order_id,
            "discount_amount": discount_amount,
            "idempotency_key": idempotency_key,
        },
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload


async def release_coupon(
    *,
    coupon_code: str,
    lock_ref: str,
    x_user_id: str | None,
    x_session_id: str | None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/coupon/release",
        method="POST",
        payload={
            "coupon_code": coupon_code,
            "lock_ref": lock_ref,
        },
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload


async def quote_redeem_points(
    *,
    cart_id: int,
    requested_points: int,
    currency: str,
    subtotal: float,
    x_user_id: str | None,
    x_session_id: str | None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/loyalty/redeem/quote",
        method="POST",
        payload={
            "cart_id": cart_id,
            "requested_points": requested_points,
            "currency": currency,
            "subtotal": subtotal,
        },
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload


async def commit_redeem_points(
    *,
    order_id: str,
    cart_id: int,
    points_to_redeem: int,
    idempotency_key: str,
    x_user_id: str | None,
    x_session_id: str | None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/loyalty/redeem/commit",
        method="POST",
        payload={
            "order_id": order_id,
            "cart_id": cart_id,
            "points_to_redeem": points_to_redeem,
            "idempotency_key": idempotency_key,
        },
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload


async def release_redeemed_points(
    *,
    order_id: str,
    points_to_release: int,
    idempotency_key: str,
    x_user_id: str | None,
    x_session_id: str | None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/loyalty/redeem/release",
        method="POST",
        payload={
            "order_id": order_id,
            "points_to_release": points_to_release,
            "idempotency_key": idempotency_key,
        },
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload


async def earn_order_points(
    *,
    order_id: str,
    base_points: int,
    tier_multiplier: float,
    idempotency_key: str,
    x_user_id: str | None,
    x_session_id: str | None,
) -> dict | None:
    status, payload = _request_json(
        "/api/v1/loyalty/earn/order",
        method="POST",
        payload={
            "order_id": order_id,
            "base_points": base_points,
            "tier_multiplier": tier_multiplier,
            "idempotency_key": idempotency_key,
        },
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )
    if status >= 400:
        return None
    return payload
