"""Probe CreditChek Advanced with its published synthetic BVN only.

Run from backend/: python -m scripts.check_creditchek_test
Never logs keys, URLs, headers, BVNs, or response data.
"""

import asyncio

import httpx

from config import settings


async def main():
    if settings.ENVIRONMENT == "production" or not settings.creditchek_ready:
        raise SystemExit("CreditChek Test mode and its Test key must be enabled outside production.")
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(
            settings.CREDITCHEK_BASE_URL.rstrip("/") + "/credit/advanced",
            params={"bvn": "12345678901"},
            headers={"token": settings.creditchek_api_key, "Accept": "application/json"},
        )
    try:
        body = response.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        body = {}
    print("HTTP status:", response.status_code)
    print("Provider status:", body.get("status"))
    # Only print short status metadata, never the report body.
    print("Message:", str(body.get("message", ""))[:180])
    print("Error:", str(body.get("error", ""))[:100])
    if response.status_code != 200 or body.get("status") is not True:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
