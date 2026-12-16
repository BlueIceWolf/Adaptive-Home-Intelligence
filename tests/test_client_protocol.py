import importlib.util
import unittest
from pathlib import Path

import aiohttp
from aiohttp import web

MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "integration/custom_components/adaptive_home_intelligence/protocol.py"
)
SPEC = importlib.util.spec_from_file_location("ahi_client_protocol", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
protocol = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(protocol)


class ClientProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_malformed_and_oversized_network_responses_are_rejected(self):
        bodies = [b'{"padding":"' + b"x" * 65536 + b'"}', b"{invalid", b"[]"]
        for body in bodies:

            async def respond(request, body=body):
                return web.Response(body=body, content_type="application/json")

            app = web.Application()
            app.router.add_get("/protocol", respond)
            runner = web.AppRunner(app)
            await runner.setup()
            try:
                site = web.TCPSite(runner, "127.0.0.1", 0)
                await site.start()
                port = runner.addresses[0][1]
                async with (
                    aiohttp.ClientSession() as session,
                    session.get(f"http://127.0.0.1:{port}/protocol") as response,
                ):
                    with self.assertRaises(aiohttp.ClientError):
                        await protocol.read_json(response)
            finally:
                await runner.cleanup()

    async def test_identity_and_protocol_are_checked_after_reconnection(self):
        valid = {
            "engine_id": "engine-1",
            "engine_version": "0.1.0-alpha.1",
            "protocol": {"major": 1, "minor": 0},
            "capabilities": [],
        }
        protocol.validate_protocol(valid, "engine-1")
        for changes in (
            {"engine_id": "another-engine"},
            {"protocol": {"major": 2, "minor": 0}},
            {"protocol": {"major": True, "minor": 0}},
            {"capabilities": ["x"] * 65},
            {"unexpected": "field"},
        ):
            with self.subTest(changes=changes), self.assertRaises(aiohttp.ClientError):
                protocol.validate_protocol(valid | changes, "engine-1")
