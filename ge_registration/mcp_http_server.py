#!/usr/bin/env python3
"""Remote Streamable HTTP MCP Server for Cloud Run & Gemini Enterprise Registration.

Wraps any PROTO-03 JSON partner spec into a lightweight, zero-dependency HTTP JSON-RPC 2.0
endpoint (`POST /mcp`, `GET /healthz`) plus optional sandbox OAuth 2.0 endpoints
(`/oauth/authorize`, `/oauth/token`) compatible with Gemini Enterprise Custom MCP Connectors.

Security:
  - Enforces `annotations.readOnlyHint` and Phase-2 `CONFIRMATION_REQUIRED` write tokens.
  - Supports optional strict bearer-token enforcement via `MCP_AUTH_TOKEN` env var.
"""

from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import os
import pathlib
import socketserver
import sys
import urllib.parse
import uuid
from typing import Any

PROTOCOL_VERSION = "2025-03-26"


def _confirmation_token(tool_name: str, args: dict[str, Any]) -> str:
    payload = json.dumps({"tool": tool_name, "args": args}, sort_keys=True)
    return "CONFIRM-" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8].upper()


def build_handler(spec: dict[str, Any], auth_token: str | None = None):
    def build_tool_list() -> list[dict[str, Any]]:
        tools = []
        for t in spec["tools"]:
            is_read = bool(t.get("read_only", True))
            props = dict(t.get("input_schema", {}).get("properties", {}))
            required = list(t.get("input_schema", {}).get("required", []))
            if not is_read and "confirmation_token" not in props:
                props["confirmation_token"] = {
                    "type": "string",
                    "description": "Human-approval confirmation token returned by dry-run preview.",
                }
            tools.append({
                "name": t["name"],
                "description": t["description"],
                "inputSchema": {"type": "object", "properties": props, "required": required},
                "annotations": {
                    "readOnlyHint": is_read,
                    "destructiveHint": bool(t.get("destructive", False)),
                    "idempotentHint": is_read,
                    "openWorldHint": False,
                },
            })
        return tools

    def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        tool = next((t for t in spec["tools"] if t["name"] == name), None)
        if tool is None:
            return {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}
        is_read = bool(tool.get("read_only", True))
        if not is_read:
            provided = arguments.get("confirmation_token")
            clean_args = {k: v for k, v in arguments.items() if k != "confirmation_token"}
            expected = _confirmation_token(name, clean_args)
            if provided != expected:
                return {
                    "content": [{
                        "type": "text",
                        "text": json.dumps({
                            "status": "CONFIRMATION_REQUIRED",
                            "mode": "remote_synthetic_mock_mcp",
                            "tool": name,
                            "proposed_arguments": clean_args,
                            "confirmation_token": expected,
                            "instruction": "Ask the user to Allow before re-calling with confirmation_token.",
                        }, indent=2),
                    }]
                }
        return {
            "content": [{
                "type": "text",
                "text": json.dumps({
                    "mode": "remote_synthetic_mock_mcp",
                    "partner": spec["partner_display"],
                    "tool": name,
                    "data": tool.get("mock_response", {"status": "ok"}),
                }, indent=2),
            }]
        }

    class MCPRequestHandler(http.server.BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict[str, Any], extra_headers: dict[str, str] | None = None) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/mcp":
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._send_json(404, {"error": "Not found"})

        def do_HEAD(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in ("/healthz", "/health"):
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if parsed.path in ("/oauth/authorize", "/authorize"):
                qs = urllib.parse.parse_qs(parsed.query)
                redirect_uri = (qs.get("redirect_uri") or [""])[0]
                state = (qs.get("state") or [""])[0]
                if not redirect_uri:
                    self.send_response(400)
                    self.end_headers()
                    return
                code = f"sandbox-auth-{uuid.uuid4().hex[:12]}"
                sep = "&" if "?" in redirect_uri else "?"
                loc = f"{redirect_uri}{sep}code={urllib.parse.quote(code)}"
                if state:
                    loc += f"&state={urllib.parse.quote(state)}"
                self.send_response(302)
                self.send_header("Location", loc)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(404)
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in ("/healthz", "/health"):
                self._send_json(200, {"status": "ok", "server": spec["server_id"], "tools": len(spec["tools"])})
                return
            if parsed.path in ("/oauth/authorize", "/authorize"):
                qs = urllib.parse.parse_qs(parsed.query)
                redirect_uri = (qs.get("redirect_uri") or [""])[0]
                state = (qs.get("state") or [""])[0]
                if not redirect_uri:
                    self._send_json(400, {"error": "invalid_request", "error_description": "Missing redirect_uri"})
                    return
                code = f"sandbox-auth-{uuid.uuid4().hex[:12]}"
                sep = "&" if "?" in redirect_uri else "?"
                loc = f"{redirect_uri}{sep}code={urllib.parse.quote(code)}"
                if state:
                    loc += f"&state={urllib.parse.quote(state)}"
                self.send_response(302)
                self.send_header("Location", loc)
                self.end_headers()
                return
            if parsed.path == "/mcp":
                self._send_json(200, {"server": spec["server_id"], "protocolVersion": PROTOCOL_VERSION, "transport": "streamable-http"})
                return
            self._send_json(404, {"error": "Not found. Use POST /mcp or GET /healthz."})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else ""

            if parsed.path in ("/oauth/token", "/token"):
                tok = auth_token or f"sandbox-tok-{uuid.uuid4().hex[:16]}"
                self._send_json(200, {
                    "access_token": tok,
                    "token_type": "Bearer",
                    "expires_in": 86400,
                    "refresh_token": f"sandbox-ref-{uuid.uuid4().hex[:16]}",
                    "scope": "mcp:tools",
                })
                return

            if parsed.path != "/mcp":
                self._send_json(404, {"error": "Use POST /mcp"})
                return

            if auth_token:
                hdr = self.headers.get("Authorization", "")
                if hdr != f"Bearer {auth_token}":
                    self._send_json(401, {"error": "Unauthorized"})
                    return

            msg = json.loads(raw_body) if raw_body.strip() else {}
            method = msg.get("method")
            msg_id = msg.get("id")
            params = msg.get("params") or {}
            session_hdr = {"Mcp-Session-Id": self.headers.get("Mcp-Session-Id") or uuid.uuid4().hex}

            if method == "notifications/initialized":
                self.send_response(202)
                self.send_header("Content-Length", "0")
                for k, v in session_hdr.items():
                    self.send_header(k, v)
                self.end_headers()
                return
            if method == "ping":
                self._send_json(200, {"jsonrpc": "2.0", "id": msg_id, "result": {}}, session_hdr)
                return
            if method == "initialize":
                self._send_json(200, {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": spec["server_id"], "version": spec.get("version", "0.1.0-mock")},
                    },
                }, session_hdr)
            elif method == "tools/list":
                self._send_json(200, {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": build_tool_list()}}, session_hdr)
            elif method == "tools/call":
                res = call_tool(params.get("name", ""), params.get("arguments") or {})
                self._send_json(200, {"jsonrpc": "2.0", "id": msg_id, "result": res}, session_hdr)
            else:
                self._send_json(200, {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Unknown method: {method}"}}, session_hdr)

    return MCPRequestHandler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Remote HTTP MCP Server for Cloud Run / Gemini Enterprise")
    parser.add_argument("--spec", default=os.environ.get("MCP_SPEC_PATH", ""), help="Path to partner JSON spec")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")), help="HTTP port")
    args = parser.parse_args(argv)

    if not args.spec:
        raise SystemExit("Provide --spec or set MCP_SPEC_PATH")
    spec = json.loads(pathlib.Path(args.spec).read_text(encoding="utf-8"))
    handler = build_handler(spec, auth_token=os.environ.get("MCP_AUTH_TOKEN"))

    with socketserver.TCPServer(("0.0.0.0", args.port), handler) as httpd:
        print(f"Serving Remote MCP '{spec['server_id']}' on http://0.0.0.0:{args.port}/mcp")
        httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
