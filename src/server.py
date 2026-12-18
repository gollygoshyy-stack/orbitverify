#!/usr/bin/env python3
"""OrbitVerify HTTP endpoint (stdlib only).

  python3 src/server.py [--port 8787] [--offline-demo]

  GET  /health  -> {"status": "ok", "service": "orbitverify"}
  POST /verify  -> body: a plain invoice {pay_to, amount, network, ...}
                   or an x402 challenge {accepts: [{payTo, ...}]}
                   returns {decision, receipt}

Read-only: no keys, no signing, no funds. --offline-demo answers Horizon
lookups from the bundled fixture so judges can run it with no network.
Built with AI assistance (Teddy, an AI agent) under HAL's direction.
"""
from __future__ import annotations
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from orbitverify import Policy, evaluate, make_receipt, parse_x402_challenge

OFFLINE = "--offline-demo" in sys.argv


def handle_verify(payload: dict, fetcher=None) -> tuple[int, dict]:
    """Pure request handler (unit-testable without sockets)."""
    try:
        invoice = parse_x402_challenge(payload)
    except (ValueError, TypeError) as e:
        return 400, {"error": f"unrecognisable invoice/x402 payload: {e}"}
    # Caller-supplied policy overrides are capped, never widened silently:
    # only a lower max_amount is honoured.
    policy = Policy()
    requested_cap = payload.get("policy_max_amount")
    if isinstance(requested_cap, (int, float)) and 0 < requested_cap < policy.max_amount:
        policy = Policy(max_amount=float(requested_cap))
    decision = evaluate(invoice, policy=policy, fetcher=fetcher)
    return 200, {"decision": decision.__dict__,
                 "receipt": make_receipt(invoice, decision)}


def _offline_fetcher():
    fixture = json.load(open("fixtures/demo_invoice.json"))
    return lambda url: fixture["horizon_response"]


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok", "service": "orbitverify",
                             "offline_demo": OFFLINE})
        else:
            self._send(404, {"error": "not found; try GET /health, POST /verify"})

    def do_POST(self):
        if self.path != "/verify":
            return self._send(404, {"error": "not found; POST /verify"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, TypeError):
            return self._send(400, {"error": "body must be JSON"})
        code, body = handle_verify(payload,
                                   fetcher=_offline_fetcher() if OFFLINE else None)
        self._send(code, body)

    def log_message(self, *args):  # keep judge/demo output clean
        pass


if __name__ == "__main__":
    port = 8787
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    print(f"OrbitVerify listening on http://127.0.0.1:{port} "
          f"(offline_demo={OFFLINE}) — POST /verify, GET /health")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
