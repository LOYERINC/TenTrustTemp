"""Server-only CreditChek widget session contract.

The widget is a separate identity/liveness path. Its v2 React SDK does not
complete income or credit modules, even when the dashboard lists them.
Session ownership and case consent must be enforced by a caller before this
adapter is exposed through a tenant route.
"""

from uuid import UUID

import httpx
from fastapi import HTTPException

from config import settings


class CreditChekWidget:
    async def _request(self, method: str, path: str, *, payload=None) -> dict:
        if not settings.creditchek_widget_ready:
            raise HTTPException(503, "CreditChek widget is not configured for this mode.")
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.request(
                    method,
                    settings.CREDITCHEK_BASE_URL.rstrip("/") + path,
                    json=payload,
                    headers={
                        "token": settings.creditchek_api_key,
                        "Accept": "application/json",
                    },
                )
        except httpx.RequestError:
            raise HTTPException(503, "CreditChek widget is temporarily unavailable.") from None
        if response.status_code in (400, 401, 403, 404):
            raise HTTPException(503, "CreditChek widget credentials or setup are unavailable.")
        if response.status_code >= 400:
            raise HTTPException(503, "CreditChek widget is temporarily unavailable.")
        try:
            body = response.json()
        except ValueError:
            raise HTTPException(502, "Invalid CreditChek widget response.") from None
        if not isinstance(body, dict) or body.get("success") is not True:
            raise HTTPException(502, "CreditChek widget did not return a valid session.")
        data = body.get("data")
        if not isinstance(data, dict):
            raise HTTPException(502, "Invalid CreditChek widget response.")
        return data

    @staticmethod
    def _session_id(value: object) -> str:
        try:
            return str(UUID(str(value)))
        except (ValueError, TypeError, AttributeError):
            raise HTTPException(502, "Invalid CreditChek widget session ID.") from None

    @staticmethod
    def _services(value: object) -> dict[str, str]:
        if not isinstance(value, dict) or not value:
            raise HTTPException(502, "CreditChek widget services are missing.")
        allowed = {"bvn", "nin", "identity", "liveness"}
        if not set(value).issubset(allowed):
            raise HTTPException(502, "CreditChek widget has unsupported modules enabled.")
        services = {}
        for name, item in value.items():
            status = item.get("status") if isinstance(item, dict) else None
            if status not in ("pending", "completed", "failed"):
                raise HTTPException(502, "Invalid CreditChek widget service status.")
            services[name] = status
        return services

    async def create_session(self) -> dict:
        data = await self._request(
            "POST",
            "/auth/widget-session/token",
            payload={"widgetId": settings.creditchek_widget_id},
        )
        public_key = data.get("publicKey")
        if not isinstance(public_key, str) or not public_key:
            raise HTTPException(502, "CreditChek widget public key is missing.")
        return {
            "session_id": self._session_id(data.get("sessionId")),
            "widget_id": settings.creditchek_widget_id,
            "public_key": public_key,
            "status": data.get("status"),
            "services": self._services(data.get("services")),
        }

    async def get_session(self, session_id: str) -> dict:
        # Reject a malformed ID before constructing a URL. The caller must also
        # enforce that this session belongs to the authenticated case/subject.
        normalized = self._session_id(session_id)
        data = await self._request("GET", "/auth/widget-session/" + normalized)
        if self._session_id(data.get("sessionId")) != normalized:
            raise HTTPException(502, "CreditChek widget session mismatch.")
        services = self._services(data.get("services"))
        status = data.get("status")
        if status not in ("active", "completed", "failed"):
            raise HTTPException(502, "Invalid CreditChek widget session status.")
        return {
            "status": status,
            "services": services,
            "verified": status == "completed" and all(
                item == "completed" for item in services.values()
            ),
        }
