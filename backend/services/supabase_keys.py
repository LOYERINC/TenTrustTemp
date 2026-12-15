"""Headers for Supabase legacy JWT keys and newer opaque API keys."""

from config import settings


def service_headers() -> dict[str, str]:
    key = settings.SUPABASE_SERVICE_ROLE_KEY
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    return headers
