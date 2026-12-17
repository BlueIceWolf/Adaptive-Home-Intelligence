import json
import tempfile
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Self
from unittest.mock import patch
from urllib.error import HTTPError

from engine.discovery import (
    _supervisor_request,
    register_supervisor_discovery,
    unregister_supervisor_discovery,
)


class _Response:
    def __init__(self, data: dict[str, object]) -> None:
        self.data = data

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        return json.dumps(self.data).encode("utf-8")


class SupervisorDiscoveryTests(unittest.TestCase):
    def test_supervisor_redirect_does_not_forward_token(self) -> None:
        paths = []

        class RedirectHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                paths.append(self.path)
                self.send_response(302)
                self.send_header("Location", "/leaked-token")
                self.end_headers()

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with (
                patch(
                    "engine.discovery.SUPERVISOR_URL",
                    f"http://127.0.0.1:{server.server_port}",
                ),
                self.assertRaises(HTTPError),
            ):
                _supervisor_request("test-supervisor-token", "GET", "/addons/self/info")
            self.assertEqual(paths, ["/addons/self/info"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_old_registration_is_removed_and_shutdown_cleans_up(self) -> None:
        old_id, new_id = str(uuid.uuid4()), str(uuid.uuid4())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registration"
            path.write_text(old_id, encoding="ascii")
            with patch(
                "engine.discovery._supervisor_request",
                side_effect=[{}, {"hostname": "engine.local"}, {"uuid": new_id}, {}],
            ) as request:
                self.assertEqual(
                    register_supervisor_discovery("token", "engine-1", 8443, path),
                    new_id,
                )
                unregister_supervisor_discovery("token", path)
            self.assertFalse(path.exists())
            self.assertEqual(
                request.call_args_list[0].args,
                ("token", "DELETE", f"/discovery/{old_id}"),
            )
            self.assertEqual(
                request.call_args_list[-1].args,
                ("token", "DELETE", f"/discovery/{new_id}"),
            )

    def test_registration_uses_supervisor_hostname_and_persists_uuid(self) -> None:
        registration_id = str(uuid.uuid4())
        requests = []

        def fake_urlopen(request, timeout):
            requests.append((request, timeout))
            if request.full_url.endswith("/addons/self/info"):
                return _Response(
                    {"result": "ok", "data": {"hostname": "ahi-engine.local"}}
                )
            return _Response({"result": "ok", "data": {"uuid": registration_id}})

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "supervisor_discovery_id"
            with patch("engine.discovery.urlopen", side_effect=fake_urlopen):
                result = register_supervisor_discovery(
                    "supervisor-token",
                    "engine-1",
                    8443,
                    path,
                )

            self.assertEqual(result, registration_id)
            self.assertEqual(path.read_text(encoding="ascii"), registration_id)
            self.assertEqual(len(requests), 2)
            self.assertEqual(requests[0][0].method, "GET")
            self.assertEqual(
                requests[0][0].full_url, "http://supervisor/addons/self/info"
            )
            self.assertEqual(
                requests[0][0].get_header("Authorization"),
                "Bearer supervisor-token",
            )
            self.assertEqual(requests[1][0].method, "POST")
            self.assertEqual(requests[1][1], 5)
            payload = json.loads(requests[1][0].data)
            self.assertEqual(
                payload["config"],
                {"host": "ahi-engine.local", "port": 8443, "engine_id": "engine-1"},
            )
            self.assertNotIn("supervisor-token", requests[1][0].data.decode())

    def test_registration_rejects_an_invalid_supervisor_envelope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "supervisor_discovery_id"
            with (
                patch(
                    "engine.discovery.urlopen",
                    return_value=_Response({"result": "error", "data": {}}),
                ),
                patch("engine.discovery.time.sleep"),
                self.assertRaisesRegex(
                    RuntimeError, "Supervisor discovery registration failed"
                ),
            ):
                register_supervisor_discovery(
                    "supervisor-token", "engine-1", 8443, path
                )


if __name__ == "__main__":
    unittest.main()
