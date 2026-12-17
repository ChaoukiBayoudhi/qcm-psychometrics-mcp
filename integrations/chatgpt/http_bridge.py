#!/usr/bin/env python3
"""Stdlib HTTP bridge exposing engine functions for Custom GPT Actions / ngrok."""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import qcm_psychometrics_mcp.engine as engine  # noqa: E402

TOOLS = {'load_qcm_bank': engine.load_qcm_bank, 'audit_item': engine.audit_item, 'audit_bank': engine.audit_bank, 'diagnose_response': engine.diagnose_response, 'export_bank': engine.export_bank}


class Handler(BaseHTTPRequestHandler):
    def _json(self, code: int, payload: object) -> None:
        body = json.dumps(payload, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if urlparse(self.path).path in ("/", "/health"):
            self._json(200, {"ok": True, "tools": list(TOOLS)})
            return
        self._json(404, {"error": "not_found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        prefix = "/tools/"
        if not path.startswith(prefix):
            self._json(404, {"error": "not_found"})
            return
        name = path[len(prefix) :]
        fn = TOOLS.get(name)
        if fn is None:
            self._json(404, {"error": "unknown_tool", "tool": name})
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode() or "{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "invalid_json"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"error": "body_must_be_object"})
            return
        try:
            result = fn(**payload)
        except TypeError as exc:
            self._json(400, {"error": "bad_arguments", "detail": str(exc)})
            return
        except Exception as exc:  # noqa: BLE001
            self._json(500, {"error": "engine_error", "detail": str(exc)})
            return
        self._json(200, result)

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main() -> int:
    host, port = "127.0.0.1", 8080
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    httpd = HTTPServer((host, port), Handler)
    print(f"http_bridge for qcm-psychometrics-mcp on http://{host}:{port} tools={list(TOOLS)}", flush=True)
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
