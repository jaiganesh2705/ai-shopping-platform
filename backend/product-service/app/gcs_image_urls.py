import logging
import os
import time
from datetime import timedelta
from urllib.parse import unquote, urlparse

from google.auth.transport.requests import Request
from google.cloud import storage

LOGGER = logging.getLogger(__name__)

GCS_PUBLIC_BASE_URL = os.getenv("GCS_PUBLIC_BASE_URL", "https://storage.googleapis.com")
IMAGE_RELATIVE_BASE_URL = os.getenv(
    "PRODUCT_IMAGE_BASE_URL",
    "https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets",
)
SIGNED_URLS_ENABLED = os.getenv("GCS_SIGNED_URLS_ENABLED", "true").lower() not in {"0", "false", "no"}
SIGNED_URL_TTL_SECONDS = int(os.getenv("GCS_SIGNED_URL_TTL_SECONDS", "1800"))
SIGNED_URL_CACHE_SECONDS = int(os.getenv("GCS_SIGNED_URL_CACHE_SECONDS", "300"))

_STORAGE_CLIENT: storage.Client | None = None
_SIGN_CACHE: dict[tuple[str, str], tuple[str, float]] = {}


def _get_storage_client() -> storage.Client:
    global _STORAGE_CLIENT
    if _STORAGE_CLIENT is None:
        project = os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("GCLOUD_PROJECT") or os.getenv("GCP_PROJECT")
        _STORAGE_CLIENT = storage.Client(project=project) if project else storage.Client()
    return _STORAGE_CLIENT


def _to_public_url(raw_url: str | None) -> str | None:
    if not raw_url:
        return raw_url

    if raw_url.startswith("http://") or raw_url.startswith("https://"):
        return raw_url

    if raw_url.startswith("gs://"):
        bucket_path = raw_url[5:]
        if "/" in bucket_path:
            bucket, object_path = bucket_path.split("/", 1)
        else:
            bucket, object_path = bucket_path, ""
        if object_path:
            return f"{GCS_PUBLIC_BASE_URL.rstrip('/')}/{bucket}/{object_path.lstrip('/')}"
        return f"{GCS_PUBLIC_BASE_URL.rstrip('/')}/{bucket}"

    normalized_path = raw_url.lstrip("/")
    return f"{IMAGE_RELATIVE_BASE_URL.rstrip('/')}/{normalized_path}"


def _extract_bucket_and_object(url: str) -> tuple[str, str] | None:
    if not url:
        return None

    if url.startswith("gs://"):
        path = url[5:]
        if "/" not in path:
            return None
        bucket, object_path = path.split("/", 1)
        return bucket, object_path

    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.lstrip("/")

    if host == "storage.googleapis.com" and path.startswith("download/storage/v1/b/"):
        # API style URL: /download/storage/v1/b/{bucket}/o/{object}
        prefix = "download/storage/v1/b/"
        suffix = path[len(prefix):]
        if "/o/" not in suffix:
            return None
        bucket, object_path = suffix.split("/o/", 1)
        return unquote(bucket), unquote(object_path)

    if host in {"storage.googleapis.com", "storage.cloud.google.com"}:
        if not path or "/" not in path:
            return None
        bucket, object_path = path.split("/", 1)
        return unquote(bucket), unquote(object_path)

    return None


def _sign_gcs_url(bucket: str, object_path: str, ttl_seconds: int) -> str | None:
    if not SIGNED_URLS_ENABLED:
        return None

    now = time.time()
    cache_key = (bucket, object_path)
    cached = _SIGN_CACHE.get(cache_key)
    if cached and cached[1] > now:
        return cached[0]

    blob = _get_storage_client().bucket(bucket).blob(object_path)
    expiration = timedelta(seconds=max(ttl_seconds, 60))

    try:
        signed_url = blob.generate_signed_url(version="v4", expiration=expiration, method="GET")
    except Exception:
        try:
            creds = _get_storage_client()._credentials  # pylint: disable=protected-access
            creds.refresh(Request())
            service_account_email = getattr(creds, "service_account_email", None)
            access_token = getattr(creds, "token", None)
            if not service_account_email or not access_token:
                raise RuntimeError("Missing service account email or access token for IAM-based signing")
            signed_url = blob.generate_signed_url(
                version="v4",
                expiration=expiration,
                method="GET",
                service_account_email=service_account_email,
                access_token=access_token,
            )
        except Exception as sign_error:
            LOGGER.warning("Unable to generate signed URL for gs://%s/%s: %s", bucket, object_path, sign_error)
            return None

    _SIGN_CACHE[cache_key] = (signed_url, now + max(SIGNED_URL_CACHE_SECONDS, 30))
    return signed_url


def resolve_image_url(raw_url: str | None) -> str | None:
    public_url = _to_public_url(raw_url)
    if not public_url:
        return public_url

    bucket_and_object = _extract_bucket_and_object(raw_url or "")
    if bucket_and_object is None:
        bucket_and_object = _extract_bucket_and_object(public_url)

    if bucket_and_object is None:
        return public_url

    bucket, object_path = bucket_and_object
    signed = _sign_gcs_url(bucket, object_path, SIGNED_URL_TTL_SECONDS)
    return signed or public_url
