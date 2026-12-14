"""Authenticate and durably retain CreditChek webhook events without acting on them.

The widget and generic webhook guides document different signing headers.
Both documented forms are accepted, with a matching environment key. A signed
delivery is evidence of receipt, not evidence that a tenant passed verification.
"""

import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request

from config import settings
from verification.service import now


MAX_BODY_BYTES = 8 * 1024 * 1024
MAX_AGE_SECONDS = 300


def authenticate(request: Request, raw: bytes) -> str:
    """Return a stable delivery identifier only after signature verification."""
    if not settings.CREDITCHEK_WEBHOOK_ENABLED or not (
        settings.creditchek_api_key or settings.CREDITCHEK_APP_WEBHOOK_SECRET
    ):
        raise HTTPException(503, "CreditChek webhook is not configured.")
    secret = settings.creditchek_api_key
    delivery_id = request.headers.get("webhook-id")
    timestamp = request.headers.get("webhook-timestamp")
    signature = request.headers.get("webhook-signature")
    if any((delivery_id, timestamp, signature)):
        if not secret:
            raise HTTPException(401, "Invalid CreditChek webhook signature.")
        if not all((delivery_id, timestamp, signature)) or len(delivery_id) > 200:
            raise HTTPException(401, "Invalid CreditChek webhook signature.")
        try:
            sent_at = int(timestamp)
        except ValueError:
            raise HTTPException(401, "Invalid CreditChek webhook signature.") from None
        current = int(datetime.now(timezone.utc).timestamp())
        if abs(current - sent_at) > MAX_AGE_SECONDS:
            raise HTTPException(401, "CreditChek webhook timestamp expired.")
        signed = delivery_id.encode() + b"." + timestamp.encode() + b"." + raw
        expected = base64.b64encode(hmac.new(
            secret.encode(), signed, hashlib.sha256
        ).digest()).decode()
        candidates = [part.removeprefix("v1,") for part in signature.split()]
        if not any(hmac.compare_digest(expected, item) for item in candidates):
            raise HTTPException(401, "Invalid CreditChek webhook signature.")
        return "signed:" + delivery_id
    legacy = request.headers.get("x-auth-signature")
    app_secret = (
        settings.CREDITCHEK_APP_WEBHOOK_SECRET
        if settings.ENVIRONMENT == "production" and not settings.CREDITCHEK_TEST_MODE
        else ""
    )
    accepted = (secret, app_secret)
    if not legacy or not any(
        candidate and hmac.compare_digest(legacy, candidate) for candidate in accepted
    ):
        raise HTTPException(401, "Invalid CreditChek webhook signature.")
    return "legacy:" + hashlib.sha256(raw).hexdigest()


async def receive(request: Request, svc) -> dict:
    raw = await request.body()
    if not raw or len(raw) > MAX_BODY_BYTES:
        raise HTTPException(413, "CreditChek webhook payload size is invalid.")
    delivery = authenticate(request, raw)
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "Invalid CreditChek webhook JSON.") from None
    if not isinstance(payload, dict):
        raise HTTPException(400, "Invalid CreditChek webhook payload.")
    event = payload.get("event")
    if not isinstance(event, str) or not 0 < len(event) <= 100:
        raise HTTPException(400, "Invalid CreditChek webhook event.")
    digest = svc.vault.digest(delivery, "creditchek_event")
    await svc.repo.store.request(
        "POST",
        "verification_webhook_events",
        params={"on_conflict": "event_hash"},
        headers={"Prefer": "resolution=ignore-duplicates"},
        json={
            "event_hash": digest,
            "event_type": "creditchek:" + event,
            "raw_response_encrypted": svc.vault.encrypt(
                payload, "webhook:" + digest
            ),
            "expires_at": (
                now() + timedelta(days=settings.DATA_RETENTION_DAYS)
            ).isoformat(),
        },
    )
    return {"received": True}
