import base64
import json
import logging
import re
import secrets
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from engine.health import (
    ENGINE_VERSION,
    PROTOCOL_MAJOR,
    PROTOCOL_MINOR,
    health_response,
)
from engine.pairing import PAIRING_TTL_SECONDS, PairingStore

MAX_REQUEST_BYTES = 64 * 1024
LOGGER = logging.getLogger(__name__)


class EngineServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 16

    def __init__(
        self,
        address: tuple[str, int],
        pairing_store: PairingStore,
        *,
        pairing_codes_enabled: bool = False,
        pairing_admin_code: str | None = None,
        engine_id: str = "unknown",
    ) -> None:
        super().__init__(address, EngineHandler)
        self.pairing_store = pairing_store
        self.pairing_codes_enabled = pairing_codes_enabled
        self.pairing_admin_code = pairing_admin_code
        self.pairing_enabled_until = (
            time.time() + PAIRING_TTL_SECONDS if pairing_codes_enabled else 0.0
        )
        self.engine_id = engine_id
        self._pairing_requests: dict[str, list[float]] = {}
        self._pairing_request_lock = threading.Lock()
        self.request_queue_size = 16
        self._active_requests = threading.BoundedSemaphore(16)
        self.socket_timeout = 10

    def get_request(self) -> tuple[Any, Any]:
        request, client_address = super().get_request()
        request.settimeout(self.socket_timeout)
        return request, client_address

    def process_request(self, request: Any, client_address: Any) -> None:
        if not self._active_requests.acquire(blocking=False):
            try:
                request.close()
            except OSError:
                return
            return
        super().process_request(request, client_address)

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        def expire_connection() -> None:
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            request.close()

        deadline = threading.Timer(self.socket_timeout, expire_connection)
        deadline.daemon = True
        deadline.start()
        try:
            super().process_request_thread(request, client_address)
        finally:
            deadline.cancel()
            self._active_requests.release()

    def allow_pairing_request(self, client_address: str) -> bool:
        now = time.time()
        with self._pairing_request_lock:
            if not self.pairing_codes_enabled or now >= self.pairing_enabled_until:
                return False
            for address in list(self._pairing_requests):
                timestamps = [
                    timestamp
                    for timestamp in self._pairing_requests[address]
                    if now - timestamp < 300
                ]
                if timestamps:
                    self._pairing_requests[address] = timestamps
                else:
                    del self._pairing_requests[address]
            if len(self._pairing_requests) >= 128:
                oldest = min(
                    self._pairing_requests,
                    key=lambda address: max(self._pairing_requests[address]),
                )
                del self._pairing_requests[oldest]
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

    def disable_pairing(self) -> None:
        with self._pairing_request_lock:
            self.pairing_codes_enabled = False
            self.pairing_enabled_until = 0.0


class EngineHandler(BaseHTTPRequestHandler):
    server: EngineServer
    timeout = 10

    def handle(self) -> None:
        try:
            super().handle()
        except OSError:
            LOGGER.debug("Engine connection closed before request completion")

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
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or self.headers.get("Transfer-Encoding") is not None:
            raise ValueError("missing content length")
        length_header = lengths[0]
        length = int(length_header)
        if length < 1 or length > MAX_REQUEST_BYTES:
            raise ValueError("invalid content length")
        if self.headers.get("Content-Type", "").split(";", 1)[0] != "application/json":
            raise ValueError("invalid content type")
        body = self.rfile.read(length)
        if len(body) != length or self.headers.get("Transfer-Encoding") is not None:
            raise ValueError("incomplete or ambiguous request body")
        data = json.loads(body)
        if not isinstance(data, dict):
            raise TypeError("JSON root must be an object")
        return data

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            self._send_json(200, health_response(self.server.engine_id))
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
                    "capabilities": ["durable_pairing_v1"],
                    "engine_id": self.server.engine_id,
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
        try:
            self._handle_post()
        except OSError:
            self._send_json(503, {"error": "storage_unavailable"})
        except UnicodeError:
            self._send_json(400, {"error": "invalid_request"})

    def _handle_post(self) -> None:
        path = urlparse(self.path).path
        try:
            data = self._read_json()
        except (TypeError, ValueError, UnicodeError):
            self._send_json(400, {"error": "invalid_request"})
            return

        if path == "/pairing/transaction":
            self._handle_transaction(data)
            return
        if path == "/pairing/revoke":
            installation_id = self.headers.get("X-AHI-Installation-ID")
            access_key = self._decode_key(self.headers.get("X-AHI-Access-Key"))
            if data or not installation_id or access_key is None:
                self._send_json(400, {"error": "invalid_request"})
            elif self.server.pairing_store.revoke_with_key(installation_id, access_key):
                self._send_json(200, {"status": "revoked"})
            else:
                self._send_json(401, {"error": "invalid_access_key"})
            return

        if path == "/pairing/request":
            if data:
                self._send_json(400, {"error": "unknown_fields"})
                return
            if not self.server.pairing_codes_enabled:
                self._send_json(403, {"error": "pairing_disabled"})
                return
            if time.time() >= self.server.pairing_enabled_until:
                self._send_json(403, {"error": "pairing_window_expired"})
                return
            if not self.server.allow_pairing_request(self.client_address[0]):
                if not self.server.pairing_codes_enabled:
                    self._send_json(403, {"error": "pairing_disabled"})
                    return
                if time.time() >= self.server.pairing_enabled_until:
                    self._send_json(403, {"error": "pairing_window_expired"})
                    return
                self._send_json(429, {"error": "pairing_rate_limited"})
                return
            admin_code = self.headers.get("X-AHI-Pairing-Code")
            if (
                self.server.pairing_admin_code is None
                or admin_code is None
                or not admin_code.isascii()
                or not secrets.compare_digest(
                    self.server.pairing_admin_code, admin_code
                )
            ):
                self._send_json(401, {"error": "pairing_admin_authorization_required"})
                return
            try:
                pairing_code, expires_at = self.server.pairing_store.create_pairing()
            except RuntimeError:
                self._send_json(429, {"error": "too_many_pairing_requests"})
                return
            self._send_json(
                201,
                {
                    "status": "authorized",
                    "pairing_code": pairing_code,
                    "expires_at": int(expires_at),
                },
            )
            return

        if path == "/pairing/rotate":
            installation_id = self.headers.get("X-AHI-Installation-ID")
            old_access_key_text = self.headers.get("X-AHI-Access-Key")
            code = data.get("pairing_code")
            new_access_key_text = data.get("access_key")
            transaction_id = data.get("transaction_id")
            if set(data) - {"pairing_code", "access_key", "transaction_id"}:
                self._send_json(400, {"error": "unknown_fields"})
                return
            if (
                installation_id is None
                or old_access_key_text is None
                or not isinstance(code, str)
                or len(code) != 32
                or not code.isascii()
                or not isinstance(new_access_key_text, str)
            ):
                self._send_json(400, {"error": "invalid_request"})
                return
            try:
                old_access_key = base64.b64decode(old_access_key_text, validate=True)
                new_access_key = base64.b64decode(new_access_key_text, validate=True)
            except (ValueError, base64.binascii.Error):
                self._send_json(400, {"error": "invalid_request"})
                return
            if len(old_access_key) != 32 or len(new_access_key) != 32:
                self._send_json(400, {"error": "invalid_request"})
                return
            if transaction_id is None:
                if not self.server.pairing_codes_enabled:
                    self._send_json(403, {"error": "pairing_disabled"})
                    return
                if time.time() >= self.server.pairing_enabled_until:
                    self._send_json(403, {"error": "pairing_window_expired"})
                    return
                transaction_id = self.server.pairing_store.rotate_key_with_pairing(
                    code, installation_id, old_access_key, new_access_key
                )
                if transaction_id is None:
                    self._send_json(401, {"error": "rotation_not_valid"})
                    return
                self._send_json(
                    202,
                    {
                        "status": "pending",
                        "transaction_id": transaction_id,
                        "expires_in": PAIRING_TTL_SECONDS,
                    },
                )
                return
            if not isinstance(transaction_id, str):
                self._send_json(400, {"error": "invalid_request"})
                return
            if not self.server.pairing_store.confirm_rotation(
                transaction_id,
                installation_id,
                old_access_key,
                new_access_key,
            ):
                self._send_json(409, {"error": "rotation_transaction_invalid"})
                return
            self.server.disable_pairing()
            self._send_json(200, {"status": "rotated"})
            return

        if path in {"/pairing/enroll", "/pairing/recover"}:
            code = data.get("pairing_code")
            installation_id = data.get("installation_id")
            access_key_text = data.get("access_key")
            transaction_id = data.get("transaction_id")
            if set(data) - {
                "pairing_code",
                "installation_id",
                "access_key",
                "transaction_id",
            }:
                self._send_json(400, {"error": "unknown_fields"})
                return
            if (
                not isinstance(code, str)
                or len(code) != 32
                or not code.isascii()
                or not isinstance(installation_id, str)
                or not isinstance(access_key_text, str)
                or not 1 <= len(installation_id) <= 128
                or (transaction_id is not None and not isinstance(transaction_id, str))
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
            if transaction_id is None:
                if not self.server.pairing_codes_enabled:
                    self._send_json(403, {"error": "pairing_disabled"})
                    return
                if time.time() >= self.server.pairing_enabled_until:
                    self._send_json(403, {"error": "pairing_window_expired"})
                    return
                transaction_id = self.server.pairing_store.prepare_enrollment(
                    code,
                    installation_id,
                    access_key,
                    replace_existing=path == "/pairing/recover",
                )
                if transaction_id is None:
                    self._send_json(401, {"error": "pairing_not_valid"})
                    return
                self._send_json(
                    202,
                    {
                        "status": "pending",
                        "transaction_id": transaction_id,
                        "expires_in": PAIRING_TTL_SECONDS,
                    },
                )
                return
            if not self.server.pairing_store.store_pending_key(
                transaction_id, access_key
            ):
                self._send_json(409, {"error": "pairing_transaction_invalid"})
                return
            self.server.disable_pairing()
            self._send_json(200, {"status": "enrolled"})
            return

        self._send_json(404, {"error": "not_found"})

    @staticmethod
    def _decode_key(value: str | None) -> bytes | None:
        try:
            key = (
                base64.b64decode(value, validate=True)
                if isinstance(value, str)
                else b""
            )
        except (ValueError, base64.binascii.Error):
            return None
        return key if len(key) == 32 else None

    def _handle_transaction(self, data: dict[str, Any]) -> None:
        operation = data.get("operation")
        transaction_id = data.get("transaction_id")
        installation_id = data.get("installation_id")
        key = self._decode_key(data.get("access_key"))
        if (
            set(data)
            - {"operation", "transaction_id", "installation_id", "access_key", "mode"}
            or not isinstance(operation, str)
            or operation not in {"prepare", "status", "commit", "cancel"}
            or not isinstance(transaction_id, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", transaction_id)
            or not isinstance(installation_id, str)
            or not 1 <= len(installation_id) <= 128
            or key is None
        ):
            self._send_json(400, {"error": "invalid_request"})
            return
        store = self.server.pairing_store
        if operation == "prepare":
            if not isinstance(data.get("mode"), str):
                self._send_json(400, {"error": "invalid_request"})
                return
            code = self.headers.get("X-AHI-Pairing-Code")
            if not self.server.allow_pairing_request(self.client_address[0]):
                self._send_json(403, {"error": "pairing_not_authorized"})
                return
            if (
                code is None
                or not code.isascii()
                or self.server.pairing_admin_code is None
                or not secrets.compare_digest(code, self.server.pairing_admin_code)
            ):
                self._send_json(401, {"error": "pairing_not_authorized"})
                return
            try:
                state = store.prepare_transaction(
                    transaction_id,
                    installation_id,
                    key,
                    data.get("mode"),
                    self._decode_key(self.headers.get("X-AHI-Access-Key")),
                )
            except RuntimeError:
                self._send_json(429, {"error": "too_many_transactions"})
                return
            if state is None:
                self._send_json(409, {"error": "transaction_conflict"})
                return
        else:
            state = store.transaction_status(transaction_id, installation_id, key)
            if state is None:
                self._send_json(404, {"error": "transaction_unknown"})
                return
            if operation == "commit":
                if not store.commit_transaction(transaction_id, installation_id, key):
                    self._send_json(409, {"error": "transaction_conflict"})
                    return
                self.server.disable_pairing()
                state = "committed"
            elif operation == "cancel":
                if not store.cancel_transaction(transaction_id, installation_id, key):
                    self._send_json(409, {"error": "transaction_conflict"})
                    return
                state = "cancelled"
        self._send_json(200, {"state": state})


def create_tls_context(certificate: Path, private_key: Path) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_cert_chain(certfile=str(certificate), keyfile=str(private_key))
    context.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20")
    return context
