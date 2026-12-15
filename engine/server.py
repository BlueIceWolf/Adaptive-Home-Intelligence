import base64
import json
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from engine.health import ENGINE_VERSION, PROTOCOL_MAJOR, PROTOCOL_MINOR, health_response
from engine.pairing import PairingStore, generate_access_key


MAX_REQUEST_BYTES = 64 * 1024


class EngineServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        address: tuple[str, int],
        pairing_store: PairingStore,
        *,
        pairing_codes_enabled: bool = True,
    ) -> None:
        super().__init__(address, EngineHandler)
        self.pairing_store = pairing_store
        self.pairing_codes_enabled = pairing_codes_enabled
        self._pairing_requests: dict[str, list[float]] = {}
        self._pairing_request_lock = threading.Lock()

    def allow_pairing_request(self, client_address: str) -> bool:
        now = time.time()
        with self._pairing_request_lock:
            timestamps = [
                timestamp
                for timestamp in self._pairing_requests.get(client_address, [])
                if now - timestamp < 300
            ]
            if len(timestamps) >= 3:
                self._pairing_requests[client_address] = timestamps
                return False
            timestamps.append(now)
            self._pairing_requests[client_address] = timestamps
            return True


class EngineHandler(BaseHTTPRequestHandler):
    server: EngineServer

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, status: int, data: dict[str, Any]) -> None:
        body = json.dumps(data, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            raise ValueError("missing content length")
        length = int(length_header)
        if length < 1 or length > MAX_REQUEST_BYTES:
            raise ValueError("invalid content length")
        if self.headers.get("Content-Type", "").split(";", 1)[0] != "application/json":
            raise ValueError("invalid content type")
        body = self.rfile.read(length)
        data = json.loads(body)
        if not isinstance(data, dict):
            raise ValueError("JSON root must be an object")
        return data

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            self._send_json(200, health_response())
            return
        if path == "/protocol":
            installation_id = self.headers.get("X-AHI-Installation-ID")
            access_key = self.headers.get("X-AHI-Access-Key")
            if not self._authenticate(installation_id, access_key):
                self._send_json(401, {"error": "invalid_access_key"})
                return
            self._send_json(
                200,
                {
                    "engine_version": ENGINE_VERSION,
                    "protocol": {"major": PROTOCOL_MAJOR, "minor": PROTOCOL_MINOR},
                    "capabilities": [],
                },
            )
            return
        self._send_json(404, {"error": "not_found"})

    def _authenticate(
        self, installation_id: str | None, access_key_text: str | None
    ) -> bool:
        if installation_id is None or access_key_text is None:
            return False
        try:
            access_key = base64.b64decode(access_key_text, validate=True)
        except (ValueError, base64.binascii.Error):
            return False
        if len(access_key) != 32:
            return False
        return self.server.pairing_store.authenticate(installation_id, access_key)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "invalid_request"})
            return

        if path == "/pairing/request":
            if not self.server.pairing_codes_enabled:
                self._send_json(403, {"error": "pairing_disabled"})
                return
            if not self.server.allow_pairing_request(self.client_address[0]):
                self._send_json(429, {"error": "pairing_rate_limited"})
                return
            code, expires_at = self.server.pairing_store.create_pairing()
            self._send_json(
                201,
                {
                    "pairing_code": code,
                    "expires_at": int(expires_at),
                },
            )
            return

        if path == "/pairing/enroll":
            code = data.get("pairing_code")
            installation_id = data.get("installation_id")
            access_key_text = data.get("access_key")
            if (
                not isinstance(code, str)
                or not isinstance(installation_id, str)
                or not isinstance(access_key_text, str)
                or len(installation_id) > 128
            ):
                self._send_json(400, {"error": "invalid_request"})
                return
            try:
                access_key = base64.b64decode(access_key_text, validate=True)
            except (ValueError, base64.binascii.Error):
                self._send_json(400, {"error": "invalid_request"})
                return
            if len(access_key) != 32:
                self._send_json(400, {"error": "invalid_request"})
                return
            if not self.server.pairing_store.consume_pairing(
                code, installation_id, access_key
            ):
                self._send_json(401, {"error": "pairing_not_valid"})
                return
            self._send_json(200, {"status": "enrolled"})
            return

        self._send_json(404, {"error": "not_found"})


def create_tls_context(certificate: Path, private_key: Path) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_cert_chain(certfile=str(certificate), keyfile=str(private_key))
    context.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20")
    return context
