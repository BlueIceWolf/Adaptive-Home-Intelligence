import base64
import json
import socket
import ssl
import tempfile
import unittest
from http.client import HTTPSConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from engine.certificates import ensure_certificate
from engine.healthcheck import main as healthcheck
from engine.pairing import PairingStore
from engine.server import EngineServer, create_tls_context


class TlsEndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        data_directory = Path(self.temporary_directory.name)
        certificate, private_key = ensure_certificate(
            data_directory / "certificates",
            ["127.0.0.1"],
        )
        self.storage_path = data_directory / "pairings.json"
        self.engine_id = "tls-engine-1"
        self.admin_code = "administrator-authorization-code"
        self.client_context = ssl.create_default_context(cafile=str(certificate))
        self.client_context.minimum_version = ssl.TLSVersion.TLSv1_3
        self.client_context.maximum_version = ssl.TLSVersion.TLSv1_3
        self.server, self.thread = self._start_server(
            certificate,
            private_key,
            pairing_enabled=True,
        )
        self.port = self.server.server_address[1]

    def tearDown(self) -> None:
        self._stop_server()
        self.temporary_directory.cleanup()

    def _start_server(
        self,
        certificate: Path,
        private_key: Path,
        *,
        pairing_enabled: bool,
        port: int = 0,
    ) -> tuple[EngineServer, Thread]:
        server = EngineServer(
            ("127.0.0.1", port),
            PairingStore(self.storage_path),
            pairing_codes_enabled=pairing_enabled,
            pairing_admin_code=self.admin_code if pairing_enabled else None,
            engine_id=self.engine_id,
        )
        server.socket = create_tls_context(certificate, private_key).wrap_socket(
            server.socket,
            server_side=True,
            do_handshake_on_connect=False,
        )
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, thread

    def _stop_server(self) -> None:
        if self.thread.is_alive():
            self.server.shutdown()
            self.thread.join(timeout=2)
            self.server.server_close()

    def _request(
        self,
        method: str,
        path: str,
        body: dict[str, object] | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, object], str]:
        connection = HTTPSConnection(
            "127.0.0.1",
            self.port,
            context=self.client_context,
            timeout=5,
        )
        connection.connect()
        tls_version = connection.sock.version()
        request_headers = dict(headers or {})
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        connection.request(method, path, body=payload, headers=request_headers)
        response = connection.getresponse()
        data = json.loads(response.read())
        connection.close()
        return response.status, data, tls_version

    def _restart(self, *, pairing_enabled: bool) -> None:
        certificate = (
            Path(self.temporary_directory.name) / "certificates" / "server.crt"
        )
        private_key = (
            Path(self.temporary_directory.name) / "certificates" / "server.key"
        )
        self._stop_server()
        self.server, self.thread = self._start_server(
            certificate,
            private_key,
            pairing_enabled=pairing_enabled,
            port=self.port,
        )

    def test_pairing_restart_rotation_and_authentication_over_tls(self) -> None:
        status, health, tls_version = self._request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["engine_id"], self.engine_id)
        self.assertEqual(tls_version, "TLSv1.3")
        status, authorization, _ = self._request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.admin_code},
        )
        self.assertEqual(status, 201)
        pairing_code = authorization["pairing_code"]
        old_key = bytes(range(32))
        old_key_text = base64.b64encode(old_key).decode("ascii")
        status, pending, _ = self._request(
            "POST",
            "/pairing/enroll",
            {
                "pairing_code": pairing_code,
                "installation_id": "core-1",
                "access_key": old_key_text,
            },
        )
        self.assertEqual(status, 202)
        status, _, _ = self._request(
            "POST",
            "/pairing/enroll",
            {
                "pairing_code": pairing_code,
                "installation_id": "core-1",
                "access_key": old_key_text,
                "transaction_id": pending["transaction_id"],
            },
        )
        self.assertEqual(status, 200)

        self._restart(pairing_enabled=False)
        status, protocol, _ = self._request(
            "GET",
            "/protocol",
            headers={
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": old_key_text,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(protocol["engine_id"], self.engine_id)

        status, unauthorized, _ = self._request(
            "GET",
            "/protocol",
            headers={
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": base64.b64encode(b"\0" * 32).decode("ascii"),
            },
        )
        self.assertEqual(status, 401)
        self.assertEqual(unauthorized["error"], "invalid_access_key")

        self._restart(pairing_enabled=True)
        status, authorization, _ = self._request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.admin_code},
        )
        self.assertEqual(status, 201)
        rotation_code = authorization["pairing_code"]
        new_key = bytes(reversed(range(32)))
        new_key_text = base64.b64encode(new_key).decode("ascii")
        headers = {
            "X-AHI-Installation-ID": "core-1",
            "X-AHI-Access-Key": old_key_text,
        }
        status, rotation, _ = self._request(
            "POST",
            "/pairing/rotate",
            {
                "pairing_code": rotation_code,
                "access_key": new_key_text,
            },
            headers,
        )
        self.assertEqual(status, 202)

        self._restart(pairing_enabled=True)
        status, _, _ = self._request(
            "POST",
            "/pairing/rotate",
            {
                "pairing_code": rotation_code,
                "access_key": new_key_text,
                "transaction_id": rotation["transaction_id"],
            },
            headers,
        )
        self.assertEqual(status, 200)

        status, _, _ = self._request("GET", "/protocol", headers=headers)
        self.assertEqual(status, 401)
        status, protocol, tls_version = self._request(
            "GET",
            "/protocol",
            headers={
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": new_key_text,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(protocol["engine_id"], self.engine_id)
        self.assertEqual(tls_version, "TLSv1.3")

    def test_container_healthcheck_validates_the_actual_tls_service(self):
        directory = Path(self.temporary_directory.name)
        (directory / "engine_identity.json").write_text(
            json.dumps({"engine_id": self.engine_id}), encoding="utf-8"
        )
        with patch.dict(
            "os.environ", {"AHI_DATA_DIR": str(directory), "AHI_PORT": str(self.port)}
        ):
            healthcheck()
            (directory / "engine_identity.json").write_text(
                json.dumps({"engine_id": "wrong-engine"}), encoding="utf-8"
            )
            with self.assertRaises(RuntimeError):
                healthcheck()

    def test_incomplete_handshake_does_not_block_health(self) -> None:
        with socket.create_connection(("127.0.0.1", self.port), timeout=2):
            status, health, _ = self._request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["engine_id"], self.engine_id)

    def test_authorized_recovery_replaces_lost_or_revoked_key(self) -> None:
        old_key = bytes(range(32))
        code, _ = self.server.pairing_store.create_pairing()
        self.assertTrue(
            self.server.pairing_store.consume_pairing(code, "core-1", old_key)
        )
        self.assertTrue(self.server.pairing_store.revoke("core-1"))
        status, authorization, _ = self._request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.admin_code},
        )
        self.assertEqual(status, 201)
        key_text = base64.b64encode(bytes(reversed(range(32)))).decode("ascii")
        payload = {
            "pairing_code": authorization["pairing_code"],
            "installation_id": "core-1",
            "access_key": key_text,
        }
        status, pending, _ = self._request("POST", "/pairing/recover", payload)
        self.assertEqual(status, 202)
        self._restart(pairing_enabled=False)
        payload["transaction_id"] = pending["transaction_id"]
        status, _, _ = self._request("POST", "/pairing/recover", payload)
        self.assertEqual(status, 200)
        for access_key, expected_status in (
            (key_text, 200),
            (base64.b64encode(old_key).decode(), 401),
        ):
            status, _, _ = self._request(
                "GET",
                "/protocol",
                headers={
                    "X-AHI-Installation-ID": "core-1",
                    "X-AHI-Access-Key": access_key,
                },
            )
            self.assertEqual(status, expected_status)
        status, _, _ = self._request(
            "POST",
            "/pairing/recover",
            {
                "pairing_code": "0" * 32,
                "installation_id": "core-1",
                "access_key": key_text,
            },
        )
        self.assertEqual(status, 403)

    def test_untrusted_certificate_is_rejected(self) -> None:
        connection = HTTPSConnection("127.0.0.1", self.port, timeout=2)
        try:
            with self.assertRaises(ssl.SSLCertVerificationError):
                connection.request("GET", "/health")
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
