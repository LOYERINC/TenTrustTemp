"""Provider contracts based on documented identity and CreditChek APIs.

https://docs.mono.co/docs/lookup/bvn-igree
https://docs.mono.co/docs/lookup/nin-lookup
Only normalized fields and encrypted audit envelopes leave an adapter.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import httpx
from fastapi import HTTPException

from config import settings
from verification.crypto import Vault


@dataclass
class IdentityResult:
    verified: bool
    name: str
    dob: str | None
    phone: str | None
    photo: str | None
    audit_encrypted: str

    def comparison(self):
        return {
            "verified": self.verified,
            "name": self.name,
            "dob": self.dob,
            "phone": self.phone,
        }


@dataclass
class IdentitySession:
    encrypted_session: str
    methods: list[str]


class IdentityProvider(Protocol):
    async def begin_bvn(self, bvn: str, context: str) -> IdentitySession: ...
    async def send_otp(
        self, session: str, method: str, phone: str | None = None
    ) -> None: ...
    async def complete_bvn(
        self, session: str, otp: str, context: str
    ) -> IdentityResult: ...
    async def lookup_nin(
        self, nin: str, dob: str | None, context: str
    ) -> IdentityResult: ...


class LivenessProvider(Protocol):
    async def start(self, check_id: str) -> dict: ...
    async def get_result(self, check_id: str) -> dict: ...


class CreditProvider(Protocol):
    async def check(self, bvn: str, context: str) -> dict: ...


def normalized_date(value) -> str | None:
    if not isinstance(value, str):
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return None


class MonoIdentityProvider:
    def __init__(self, vault: Vault):
        self.vault = vault

    async def _post(self, path: str, payload: dict, session: str | None = None) -> dict:
        if not settings.MONO_SECRET_KEY or not settings.MONO_IDENTITY_CHECKS_ENABLED:
            raise HTTPException(503, "Mono identity lookup is not enabled.")
        headers = {
            "mono-sec-key": settings.MONO_SECRET_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if session:
            headers["x-session-id"] = session
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    settings.MONO_BASE_URL.rstrip("/") + path,
                    json=payload,
                    headers=headers,
                )
        except httpx.RequestError:
            raise HTTPException(
                503, "Identity provider is temporarily unavailable."
            ) from None
        finally:
            payload.clear()
        # No response bodies, request data, or names are logged or reflected in errors.
        if response.status_code in (400, 404, 422):
            raise HTTPException(
                422,
                "The identity record or OTP could not be verified. Check your details.",
            )
        if response.status_code >= 400:
            raise HTTPException(
                503,
                "Identity lookup is unavailable. Contact support if this continues.",
            )
        try:
            body = response.json()
            if not isinstance(body, dict) or body.get("status") != "successful":
                raise ValueError("provider status")
            return body
        except ValueError:
            raise HTTPException(502, "Invalid identity provider response.") from None

    async def begin_bvn(self, bvn: str, context: str) -> IdentitySession:
        body = await self._post(
            "/v2/lookup/bvn/initiate", {"bvn": bvn, "scope": "identity"}
        )
        data = body.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("session_id"), str):
            raise HTTPException(502, "Identity session could not be started.")
        available = data.get("methods")
        if not isinstance(available, list):
            raise HTTPException(502, "BVN verification methods were not returned.")
        methods = [
            item["method"]
            for item in available
            if isinstance(item, dict)
            and item.get("method") in ("phone", "phone_1", "email", "alternate_phone")
        ]
        if not methods:
            raise HTTPException(502, "No BVN verification methods are available.")
        return IdentitySession(
            self.vault.encrypt(data["session_id"], context + ":session"), methods
        )

    async def send_otp(
        self, session: str, method: str, phone: str | None = None
    ) -> None:
        payload = {"method": method}
        if method == "alternate_phone":
            payload["phone_number"] = phone
        await self._post("/v2/lookup/bvn/verify", payload, session)

    async def complete_bvn(
        self, session: str, otp: str, context: str
    ) -> IdentityResult:
        body = await self._post("/v2/lookup/bvn/details", {"otp": otp}, session)
        data = body.get("data")
        if not isinstance(data, dict):
            raise HTTPException(502, "BVN identity details were not returned.")
        name = " ".join(
            data[key].strip()
            for key in ("first_name", "middle_name", "last_name")
            if isinstance(data.get(key), str) and data[key].strip()
        )
        dob = normalized_date(data.get("dob"))
        phone = (
            data.get("phone_number")
            if isinstance(data.get("phone_number"), str)
            else None
        )
        return IdentityResult(
            bool(name and dob),
            name,
            dob,
            phone,
            None,
            self.vault.encrypt(body, context + ":bvn_raw"),
        )

    async def lookup_nin(
        self, nin: str, dob: str | None, context: str
    ) -> IdentityResult:
        payload = {"nin": nin}
        if dob:
            payload["date_of_birth"] = dob
        body = await self._post("/v3/lookup/nin", payload)
        data = body.get("data")
        if not isinstance(data, dict):
            raise HTTPException(502, "NIN identity details were not returned.")
        name = " ".join(
            data[key].strip()
            for key in ("firstname", "middlename", "surname")
            if isinstance(data.get(key), str) and data[key].strip()
        )
        photo = data.get("photo") if isinstance(data.get("photo"), str) else None
        dob = normalized_date(data.get("birthdate"))
        phone = (
            data.get("telephoneno")
            if isinstance(data.get("telephoneno"), str)
            else None
        )
        # Mono documents some NIN responses as name/DOB validation only, with a null photo.
        return IdentityResult(
            bool(name and dob),
            name,
            dob,
            phone,
            photo,
            self.vault.encrypt(body, context + ":nin_raw"),
        )


class ManualReviewLivenessProvider:
    async def start(self, check_id: str) -> dict:
        return {
            "check_id": check_id,
            "provider": "manual_review",
            "status": "manual_review",
            "match_score": None,
        }

    async def get_result(self, check_id: str) -> dict:
        return await self.start(check_id)


class DisabledCreditProvider:
    async def check(self, bvn: str | None = None, context: str | None = None) -> dict:
        return {"status": "not_available", "provider": None, "result": None}


class CreditChekProvider:
    """CreditChek individual Advanced report adapter.

    The vendor requires BVN in the URL query. Never log URLs, request headers,
    provider response bodies, or unencrypted BVNs. `context` binds encryption
    to the verification case and subject.
    """

    def __init__(self, vault: Vault):
        self.vault = vault

    async def check(self, bvn: str, context: str) -> dict:
        if not settings.creditchek_ready:
            raise HTTPException(503, "Credit checks are not configured.")
        if not bvn.isascii() or not bvn.isdigit() or len(bvn) != 11:
            raise HTTPException(422, "Enter a valid 11-digit BVN.")
        if settings.CREDITCHEK_TEST_MODE and bvn not in {"12345678901", "98765432101"}:
            raise HTTPException(422, "Use a published CreditChek test BVN in test mode.")
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(
                    settings.CREDITCHEK_BASE_URL.rstrip("/") + "/credit/advanced",
                    params={"bvn": bvn},
                    headers={"token": settings.creditchek_api_key,
                             "Accept": "application/json"},
                )
        except httpx.RequestError:
            raise HTTPException(503, "Credit provider is temporarily unavailable.") from None
        if response.status_code in (400, 401, 403):
            raise HTTPException(503, "Credit provider credentials or access are not enabled.")
        if response.status_code in (404, 422):
            raise HTTPException(422, "The credit report could not be retrieved.")
        if response.status_code >= 500:
            raise HTTPException(503, "Credit provider is temporarily unavailable.")
        if response.status_code >= 400:
            raise HTTPException(502, "Credit provider rejected the request.")
        try:
            body = response.json()
            if not isinstance(body, dict):
                raise ValueError("invalid response")
        except ValueError:
            raise HTTPException(502, "Invalid credit provider response.") from None
        data = body.get("data")
        if (
            body.get("status") is False
            and isinstance(body.get("message"), str)
            and body["message"].strip().casefold()
            == "no credit data available for this borrower"
        ):
            # This is CreditChek's documented neutral no-hit response.
            return {"status": "no_record", "provider": "creditchek", "result": None}
        if body.get("status") is not True or body.get("error") is True:
            raise HTTPException(502, "Credit provider did not return a report.")
        if (
            not isinstance(data, dict)
            or data.get("bvn") != bvn
            or not isinstance(data.get("score"), dict)
        ):
            raise HTTPException(502, "Invalid credit provider response.")
        summary = {"report_type": "advanced"}
        bureau_status = data.get("bureauStatus")
        if isinstance(bureau_status, dict):
            summary["bureau_count"] = sum(
                str(value).casefold() == "success"
                for value in bureau_status.values()
            )
        return {
            "status": "available",
            "provider": "creditchek",
            "result_encrypted": self.vault.encrypt(body, context + ":creditchek_raw"),
            "summary": summary,
        }


def credit_provider(vault: Vault):
    if settings.CREDITCHEK_CREDIT_ENABLED:
        return CreditChekProvider(vault)
    if settings.ENVIRONMENT == "demo":
        return DemoCreditProvider(vault)
    return DisabledCreditProvider()


_DEMO_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class DemoIdentityProvider:
    """Synthetic identity provider active only when ENVIRONMENT=demo and Mono is unconfigured."""

    def __init__(self, vault: Vault):
        self.vault = vault

    async def begin_bvn(self, bvn: str, context: str) -> IdentitySession:
        return IdentitySession(
            encrypted_session=self.vault.encrypt(
                "demo-bvn-" + bvn[-4:], context + ":bvn_session"
            ),
            methods=["phone", "email"],
        )

    async def send_otp(
        self, session: str, method: str, phone: str | None = None
    ) -> None:
        return None

    async def complete_bvn(
        self, session: str, otp: str, context: str
    ) -> IdentityResult:
        if otp != "123456":
            raise HTTPException(422, "In demo mode, use test OTP 123456.")
        body = {
            "status": "successful",
            "demo": True,
            "data": {
                "first_name": "Ada",
                "middle_name": "",
                "last_name": "Example",
                "date_of_birth": "1991-09-01",
                "phone_number1": "08012345678",
            },
        }
        return IdentityResult(
            True,
            "Ada Example",
            "1991-09-01",
            "08012345678",
            None,
            self.vault.encrypt(body, context + ":bvn_raw"),
        )

    async def lookup_nin(
        self, nin: str, dob: str | None, context: str
    ) -> IdentityResult:
        resolved_dob = normalized_date(dob) or "1991-09-01"
        body = {
            "status": "successful",
            "demo": True,
            "data": {
                "firstname": "Ada",
                "surname": "Example",
                "birthdate": resolved_dob,
                "telephoneno": "08012345678",
            },
        }
        return IdentityResult(
            True,
            "Ada Example",
            resolved_dob,
            "08012345678",
            _DEMO_PNG_B64,
            self.vault.encrypt(body, context + ":nin_raw"),
        )


class DemoCreditProvider:
    """Synthetic CreditChek provider active when demo credit checks are disabled."""

    def __init__(self, vault: Vault):
        self.vault = vault

    async def check(self, bvn: str, context: str) -> dict:
        if not bvn.isascii() or not bvn.isdigit() or len(bvn) != 11:
            raise HTTPException(422, "Enter a valid 11-digit BVN.")
        if bvn == "98765432101":
            return {"status": "no_record", "provider": "creditchek_demo", "result": None}
        if bvn != "12345678901":
            raise HTTPException(
                422,
                "In demo mode, use CreditChek test BVN 12345678901 (record) or 98765432101 (no record).",
            )
        body = {
            "status": True,
            "demo": True,
            "data": {
                "bvn": "12345678901",
                "score": 715,
                "bureaus": ["CRC", "FirstCentral", "CreditRegistry"],
                "active_loans": 1,
                "performing_loans": 1,
                "delinquent_loans": 0,
                "note": "SYNTHETIC DEMO DATA — no live credit bureau was queried.",
            },
        }
        return {
            "status": "available",
            "provider": "creditchek_demo",
            "result_encrypted": self.vault.encrypt(body, context + ":creditchek_raw"),
            "summary": {"bureau_count": 3, "report_type": "advanced", "mode": "demo"},
        }


def identity_provider(vault: Vault) -> IdentityProvider:
    if settings.MONO_IDENTITY_CHECKS_ENABLED and settings.MONO_SECRET_KEY:
        return MonoIdentityProvider(vault)
    if settings.ENVIRONMENT == "demo":
        return DemoIdentityProvider(vault)
    return MonoIdentityProvider(vault)


def liveness_provider() -> LivenessProvider:
    if settings.LIVENESS_PROVIDER != "manual_review":
        raise HTTPException(503, "The selected liveness provider is not installed.")
    return ManualReviewLivenessProvider()
