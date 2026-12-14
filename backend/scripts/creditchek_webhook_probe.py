"""Temporary CreditChek staging webhook receiver for local diagnostics only.

This does not verify vendor signatures or process customer evidence. It accepts
one test event at a random path, prints only the event name and header names,
then exits. Never use it as a production webhook or for a real verification.

Run from backend/: python -m scripts.creditchek_webhook_probe
Expose its localhost port only through a short-lived test tunnel. After the
test, disable the dashboard staging webhook and stop the tunnel. The dashboard
may retain the expired callback URL because it rejects an empty value.
"""

import json
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer


PORT = 8765
PATH = "/creditchek-test/" + secrets.token_urlsafe(24)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != PATH:
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400)
            return
        if not 0 < length <= 16384:
            self.send_error(413)
            return
        try:
            body = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeDecodeError):
            self.send_error(400)
            return
        if not isinstance(body, dict):
            self.send_error(400)
            return
        event = body.get("event")
        if not isinstance(event, str) or len(event) > 100:
            event = "(unspecified)"
        print("Received event:", event, flush=True)
        print("Signature header present:", any(
            self.headers.get(name)
            for name in ("x-auth-signature", "webhook-signature")
        ), flush=True)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"received")
        self.server.received = True

    def log_message(self, *_):
        # Do not log callback path, headers, or request body.
        pass


def main():
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    server.timeout = 90
    server.received = False
    print("Local port:", PORT, flush=True)
    print("Callback path:", PATH, flush=True)
    print("Waiting for one test event (90-second intervals)...", flush=True)
    try:
        while not server.received:
            server.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
