"""Connect the demo API to the screening Income Insight callback."""

import base64
from datetime import datetime, timezone
import hashlib
import hmac
import json
import math
import re
import time

from fastapi import APIRouter, HTTPException, Request

from config import settings
from services.manual_identity import encrypt
from services.screening_store import SupabaseStore, configured

DEMO_SUPABASE_URL = "https://whaihcxjuhbkoannmdcv.supabase.co"
router = APIRouter()


def account_binding(account_number: str) -> str:
    key = settings.CREDITCHEK_INCOME_ACCOUNT_BINDING_KEY
    return hmac.new(key.encode(), f"income:{account_number}".encode(), hashlib.sha256).hexdigest()


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def valid_income_signature(headers, body: bytes, secret: str) -> bool:
    message_id = headers.get("webhook-id", "")
    timestamp = headers.get("webhook-timestamp", "")
    signatures = headers.get("webhook-signature", "")
    if not message_id or not timestamp.isascii() or not timestamp.isdecimal() or len(timestamp) > 12 or not signatures:
        return False
    if abs(time.time() - int(timestamp)) > 300 or not secret.startswith("whsec_"):
        return False
    try:
        key = base64.b64decode(secret.removeprefix("whsec_"), validate=True)
    except ValueError:
        return False
    if len(key) < 24:
        return False
    signed = f"{message_id}.{timestamp}.".encode() + body
    expected = b"v1," + base64.b64encode(hmac.digest(key, signed, "sha256"))
    return any(hmac.compare_digest(candidate.encode(), expected) for candidate in signatures.split())


@router.post("/api/webhooks/creditchek/income")
async def creditchek_income_webhook(request: Request):
    if (
        settings.ENVIRONMENT != "demo"
        or settings.SUPABASE_URL.rstrip("/") != DEMO_SUPABASE_URL
        or not configured()
        or not settings.CREDITCHEK_INCOME_ACCOUNT_BINDING_KEY
        or not settings.CREDITCHEK_INCOME_EVIDENCE_KEY
    ):
        raise HTTPException(503, "Income Insight demo callback is not configured.")
    secret = settings.CREDITCHEK_INCOME_WEBHOOK_SECRET
    if not request.headers.get("webhook-signature"):
        signature = request.headers.get("x-auth-signature", "")
        key = settings.CREDITCHEK_INCOME_SECRET_KEY
        if not key or not hmac.compare_digest(signature.encode(), key.encode()):
            raise HTTPException(401, "Invalid webhook signature.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 256 * 1024:
            raise HTTPException(413, "Webhook payload is too large.")
        body.extend(chunk)
    if request.headers.get("webhook-signature") and not valid_income_signature(request.headers, bytes(body), secret):
        raise HTTPException(401, "Invalid webhook signature.")
    try:
        payload = json.loads(body)
    except ValueError as exc:
        raise HTTPException(400, "Invalid webhook payload.") from exc
    if not isinstance(payload, dict) or payload.get("event") not in ("income_insight", "income_insight_failure"):
        return {"received": True}
    data = payload.get("data")
    if not isinstance(data, dict): return {"received": True}
    record = data.get("record") if isinstance(data.get("record"), dict) else data
    account_number = record.get("accountNumber") or data.get("accountNumber")
    if account_number is None:
        accounts = data.get("linkedFinancialAccounts")
        # The aggregate result can only be assigned when it describes one account.
        if isinstance(accounts, list) and len(accounts) == 1 and isinstance(accounts[0], dict):
            account_number = accounts[0].get("accountNumber")
    if not isinstance(account_number, str) or not re.fullmatch(r"[0-9]{10}", account_number):
        return {"received": True}
    store = SupabaseStore()
    pending = {
        "income_match_hash": f"eq.{account_binding(account_number)}",
        "kind": "eq.statement",
        "income_status": "in.(initiating,processing)",
    }
    statement = await store.get_one("screening_private_evidence", pending)
    if not statement: return {"received": True}
    pending["id"] = f"eq.{statement['id']}"
    if payload["event"] == "income_insight_failure" or data.get("success") is False:
        await store.patch("screening_private_evidence", pending, {"income_status": "failed", "income_match_hash": None})
        return {"received": True}
    value = record.get("averageMonthlyIncome") or record.get("avgMonthlyIncome")
    try:
        monthly = float(str(value).replace(",", ""))
    except (ValueError, TypeError):
        monthly = 0
    if not math.isfinite(monthly) or monthly <= 0:
        await store.patch("screening_private_evidence", pending, {"income_status": "failed", "income_match_hash": None})
        return {"received": True}
    summary = {"average_monthly_income": round(monthly, 2), "source": "creditchek_income_insight", "received_at": stamp()}
    await store.patch("screening_private_evidence", pending, {"income_status": "complete", "income_match_hash": None, "income_result_encrypted": encrypt(summary, statement["screening_id"], encoded_key=settings.CREDITCHEK_INCOME_EVIDENCE_KEY)})
    return {"received": True}
