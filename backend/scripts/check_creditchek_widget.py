"""Check the configured CreditChek widget with the Test key, without user data.

Run from backend/: python -m scripts.check_creditchek_widget
Prints only status metadata; never prints credentials, public key, or session ID.
"""

import asyncio

from config import settings
from verification.creditchek_widget import CreditChekWidget


async def main():
    if settings.ENVIRONMENT == "production" or not settings.CREDITCHEK_TEST_MODE:
        raise SystemExit("This diagnostic only runs in CreditChek Test mode.")
    if not settings.creditchek_widget_ready:
        raise SystemExit("Set the Test key and CREDITCHEK_TEST_WIDGET_ID in backend/.env.")
    widget = CreditChekWidget()
    created = await widget.create_session()
    print("Session created:", bool(created["session_id"]))
    print("Configured services:", created["services"])
    status = await widget.get_session(created["session_id"])
    print("Session status:", status["status"])
    print("Provider verified:", status["verified"])


if __name__ == "__main__":
    asyncio.run(main())
