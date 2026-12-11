#!/usr/bin/env python3
"""Local dev reverse proxy: same-origin /api/* → pricing API (no secrets)."""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urljoin

import httpx

API_PREFIX = "/api"


class ProxyHandler(BaseHTTPRequestHandler):
    target_base: str = "http://127.0.0.1:8000"
    client: httpx.Client

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write(f"{self.address_string()} - {fmt % args}\n")

    def _proxy(self, method: str) -> None:
        if not self.path.startswith(API_PREFIX):
            self.send_error(404, "only paths under /api are proxied")
            return
        upstream_path = self.path[len(API_PREFIX) :] or "/"
        url = urljoin(self.target_base.rstrip("/") + "/", upstream_path.lstrip("/"))
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length) if length else b""
        headers = {
            k: v
            for k, v in self.headers.items()
            if k.lower() not in {"host", "connection", "content-length"}
        }
        try:
            upstream = self.client.request(method, url, content=body, headers=headers)
        except httpx.HTTPError as exc:
            self.send_error(502, f"upstream error: {exc}")
            return

        self.send_response(upstream.status_code)
        for key, value in upstream.headers.items():
            if key.lower() in {"transfer-encoding", "connection", "content-encoding"}:
                continue
            self.send_header(key, value)
        # Dev-only: allow any static origin hitting this proxy.
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Expose-Headers", "X-Latency-Ms")
        self.end_headers()
        self.wfile.write(upstream.content)

    def do_OPTIONS(self) -> None:
        if not self.path.startswith(API_PREFIX):
            self.send_error(404)
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.end_headers()

    def do_GET(self) -> None:
        self._proxy("GET")

    def do_POST(self) -> None:
        self._proxy("POST")

    def do_PUT(self) -> None:
        self._proxy("PUT")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--listen", default="127.0.0.1:8787", help="host:port to bind")
    parser.add_argument(
        "--target",
        default="http://127.0.0.1:8000",
        help="upstream API base URL (no trailing slash)",
    )
    args = parser.parse_args()
    host, _, port_s = args.listen.rpartition(":")
    if not host:
        host, port_s = "127.0.0.1", args.listen
    port = int(port_s)

    handler = type(
        "ConfiguredProxyHandler",
        (ProxyHandler,),
        {"target_base": args.target.rstrip("/"), "client": httpx.Client(timeout=60.0)},
    )
    server = ThreadingHTTPServer((host, port), handler)
    print(
        json.dumps(
            {
                "listen": f"http://{host}:{port}",
                "api_prefix": API_PREFIX,
                "target": args.target.rstrip("/"),
                "example": f"http://{host}:{port}{API_PREFIX}/health",
            }
        ),
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        handler.client.close()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())