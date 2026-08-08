import hashlib


def resolve_member_key(x_user_id: str | None, x_session_id: str | None) -> int:
    """Map user/session identity into a deterministic bigint key for loyalty tables."""
    raw = (x_user_id or "").strip()
    if raw:
        if raw.isdigit():
            return int(raw)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return int(digest[:15], 16)

    session = (x_session_id or "anonymous").strip() or "anonymous"
    digest = hashlib.sha256(f"sess:{session}".encode("utf-8")).hexdigest()
    return int(digest[:15], 16)
