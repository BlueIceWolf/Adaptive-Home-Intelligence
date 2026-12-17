import asyncio
import base64
import importlib
import sys
import tempfile
import time
import types
import unittest
from copy import deepcopy
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import aiohttp

from engine.certificates import certificate_fingerprint, ensure_certificate
from engine.pairing import PairingStore
from engine.server import EngineServer, create_tls_context
from engine.storage import JsonStore

package = types.ModuleType("ahi_durable_client_tests")
package.__path__ = [
    str(
        Path(__file__).resolve().parents[1]
        / "integration/custom_components/adaptive_home_intelligence"
    )
]
sys.modules[package.__name__] = package
client_module = importlib.import_module(package.__name__ + ".pairing")
PairingClient, PairingError = client_module.PairingClient, client_module.PairingError


class DurablePairingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.certificate, self.private_key = ensure_certificate(
            self.directory / "certificates", ["localhost"]
        )
        self.fingerprint = certificate_fingerprint(self.certificate)
        self.admin = "A" * 32
        self.engine_path = self.directory / "engine.json"
        self.journal = JsonStore(self.directory / "core.json")
        self.session = aiohttp.ClientSession()
        self.start_engine()

    def start_engine(self, enabled=True):
        self.server = EngineServer(
            ("127.0.0.1", 0),
            PairingStore(self.engine_path),
            pairing_codes_enabled=enabled,
            pairing_admin_code=self.admin,
            engine_id="durable-engine",
        )
        self.server.socket = create_tls_context(
            self.certificate, self.private_key
        ).wrap_socket(
            self.server.socket, server_side=True, do_handshake_on_connect=False
        )
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"https://127.0.0.1:{self.server.server_port}"

    async def stop_engine(self):
        await asyncio.to_thread(self.server.shutdown)
        self.server.server_close()
        self.thread.join(timeout=2)

    async def restart_engine(self, enabled=False):
        await self.stop_engine()
        self.start_engine(enabled)

    def client(self):
        async def load():
            return await asyncio.to_thread(self.journal.read) or None

        async def save(record):
            await asyncio.to_thread(self.journal.write, deepcopy(record))

        return PairingClient(
            self.session,
            self.url,
            self.fingerprint,
            "durable-engine",
            load,
            save,
            asyncio.Lock(),
        )

    async def asyncTearDown(self):
        await self.session.close()
        await self.stop_engine()
        self.temporary.cleanup()

    async def test_prepare_is_idempotent_and_wrong_key_cannot_commit(self):
        key = bytes(range(32))
        transaction = "transaction_" + "x" * 32
        store = self.server.pairing_store
        self.assertEqual(
            store.prepare_transaction(transaction, "core-1", key, "enroll"), "prepared"
        )
        self.assertEqual(
            store.prepare_transaction(transaction, "core-1", key, "enroll"), "prepared"
        )
        self.assertFalse(store.commit_transaction(transaction, "other-core", key))
        self.assertFalse(store.commit_transaction(transaction, "core-1", bytes(32)))
        self.assertTrue(store.commit_transaction(transaction, "core-1", key))
        await self.restart_engine()
        self.assertTrue(
            self.server.pairing_store.commit_transaction(transaction, "core-1", key)
        )

    async def test_revoked_key_can_be_recovered_with_same_installation_id(self):
        old = await self.client().async_pair(self.admin)
        self.assertTrue(
            self.server.pairing_store.revoke_with_key(
                old["installation_id"], base64.b64decode(old["access_key"])
            )
        )
        await self.restart_engine(enabled=True)
        active = await self.client().async_pair(self.admin, recovery=True)
        self.assertEqual(active["installation_id"], old["installation_id"])
        self.assertNotEqual(active["access_key"], old["access_key"])
        with self.assertRaises(PairingError):
            await self.client().async_protocol(old)

    async def test_missing_journal_recovery_uses_existing_entry_identity(self):
        old = await self.client().async_pair(self.admin)
        self.journal.write({})
        await self.restart_engine(enabled=True)
        client = self.client()
        client.installation_id = old["installation_id"]
        active = await client.async_pair(self.admin, recovery=True)
        self.assertEqual(active["installation_id"], old["installation_id"])
        with self.assertRaises(PairingError):
            await client.async_protocol(old)

    async def test_prepare_requires_admin_and_rejects_malformed_operations(self):
        client = self.client()
        payload = {
            "operation": "prepare",
            "transaction_id": "x" * 43,
            "installation_id": "core-1",
            "access_key": base64.b64encode(bytes(32)).decode(),
            "mode": "enroll",
        }
        with self.assertRaises(PairingError):
            await client._request("POST", "/pairing/transaction", payload=payload)
        self.assertEqual(self.server.pairing_store._transactions, {})
        async with self.session.post(
            self.url + "/pairing/transaction",
            json=payload | {"operation": []},
            ssl=aiohttp.Fingerprint(bytes.fromhex(self.fingerprint)),
        ) as response:
            self.assertEqual(response.status, 400)

    async def test_resumed_client_still_rejects_plaintext_and_wrong_fingerprint(self):
        client = self.client()
        with self.assertRaises(ValueError):
            PairingClient(
                self.session,
                "http://127.0.0.1",
                self.fingerprint,
                "durable-engine",
                client.load,
                client.save,
                asyncio.Lock(),
            )
        client.fingerprint = "00" * 32
        with self.assertRaises(aiohttp.ServerFingerprintMismatch):
            await client.async_pair(self.admin)
        self.assertEqual(self.server.pairing_store._transactions, {})

    async def test_lost_unpair_response_during_pending_rotation_resumes(self):
        old = await self.client().async_pair(self.admin)
        await self.restart_engine(enabled=True)
        client = self.client()
        request = client._request

        async def lose_commit(method, path, **kwargs):
            result = await request(method, path, **kwargs)
            if kwargs.get("payload", {}).get("operation") == "commit":
                raise aiohttp.ClientConnectionError("commit response lost")
            return result

        with (
            patch.object(client, "_request", side_effect=lose_commit),
            self.assertRaises(aiohttp.ClientConnectionError),
        ):
            await client.async_pair(self.admin, rotate=True)
        new = self.journal.read()["pending"]

        async def lose_revoke(method, path, **kwargs):
            result = await request(method, path, **kwargs)
            if path == "/pairing/revoke":
                raise aiohttp.ClientConnectionError("revoke response lost")
            return result

        with (
            patch.object(client, "_request", side_effect=lose_revoke),
            self.assertRaises(aiohttp.ClientConnectionError),
        ):
            await client.async_remove()
        await self.restart_engine()
        await self.client().async_remove()
        self.assertEqual(self.journal.read()["state"], "removed")
        for item in (old, new):
            with self.assertRaises(PairingError):
                await self.client().async_protocol(item)

    async def test_core_save_failure_sends_no_prepare(self):
        client = self.client()
        with (
            patch.object(self.journal, "write", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            await client.async_pair(self.admin)
        self.assertEqual(self.server.pairing_store._transactions, {})
        self.assertEqual(self.journal.read(), {})

    async def test_lost_prepare_response_resumes_after_both_restart(self):
        client = self.client()
        request = client._request

        async def lose_response(method, path, **kwargs):
            result = await request(method, path, **kwargs)
            if kwargs.get("payload", {}).get("operation") == "prepare":
                raise aiohttp.ClientConnectionError("response lost")
            return result

        with (
            patch.object(client, "_request", side_effect=lose_response),
            self.assertRaises(aiohttp.ClientConnectionError),
        ):
            await client.async_pair(self.admin)
        pending = self.journal.read()["pending"]
        self.assertFalse(
            self.server.pairing_store.authenticate(
                pending["installation_id"], base64.b64decode(pending["access_key"])
            )
        )
        await self.restart_engine()
        active = await self.client().async_pair()
        self.assertEqual(active["access_key"], pending["access_key"])
        self.assertIsNone(self.journal.read()["pending"])

    async def test_lost_commit_response_keeps_recoverable_key(self):
        client = self.client()
        request = client._request

        async def lose_response(method, path, **kwargs):
            result = await request(method, path, **kwargs)
            if kwargs.get("payload", {}).get("operation") == "commit":
                raise aiohttp.ClientConnectionError("response lost")
            return result

        with (
            patch.object(client, "_request", side_effect=lose_response),
            self.assertRaises(aiohttp.ClientConnectionError),
        ):
            await client.async_pair(self.admin)
        pending = self.journal.read()["pending"]
        self.assertEqual(pending["state"], "commit_requested")
        await self.restart_engine()
        active = await self.client().async_pair()
        self.assertEqual(active["access_key"], pending["access_key"])
        await self.client().async_protocol(active)

    async def test_failed_local_final_save_resumes_committed_transaction(self):
        client = self.client()
        write = self.journal.write

        def fail_final(record):
            if record.get("state") == "committed":
                raise OSError("power loss before final local save")
            write(record)

        with (
            patch.object(self.journal, "write", side_effect=fail_final),
            self.assertRaises(OSError),
        ):
            await client.async_pair(self.admin)
        self.assertIsNotNone(self.journal.read()["pending"])
        await self.restart_engine()
        active = await self.client().async_pair()
        self.assertEqual(active, self.journal.read()["active"])

    async def test_rotation_failure_preserves_old_key_until_durable_commit(self):
        old = await self.client().async_pair(self.admin)
        await self.restart_engine(enabled=True)
        client = self.client()
        request = client._request

        async def fail_commit(method, path, **kwargs):
            if kwargs.get("payload", {}).get("operation") == "commit":
                raise aiohttp.ClientConnectionError("request interrupted")
            return await request(method, path, **kwargs)

        with (
            patch.object(client, "_request", side_effect=fail_commit),
            self.assertRaises(aiohttp.ClientConnectionError),
        ):
            await client.async_pair(self.admin, rotate=True)
        await self.client().async_protocol(old)
        await self.restart_engine()
        new = await self.client().async_pair()
        self.assertNotEqual(old["access_key"], new["access_key"])
        with self.assertRaises(PairingError):
            await self.client().async_protocol(old)

    async def test_engine_commit_save_failure_rolls_back_and_retries(self):
        client = self.client()
        persist = self.server.pairing_store._persist

        def fail_commit():
            if any(
                item.state == "committed"
                for item in self.server.pairing_store._transactions.values()
            ):
                raise OSError("disk full")
            persist()

        with (
            patch.object(
                self.server.pairing_store, "_persist", side_effect=fail_commit
            ),
            self.assertRaises(PairingError),
        ):
            await client.async_pair(self.admin)
        pending = self.journal.read()["pending"]
        self.assertFalse(
            self.server.pairing_store.authenticate(
                pending["installation_id"], base64.b64decode(pending["access_key"])
            )
        )
        await self.restart_engine()
        await self.client().async_pair()

    async def test_expired_prepare_requires_new_administrator_authorization(self):
        client = self.client()
        request = client._request

        async def interrupt(method, path, **kwargs):
            if kwargs.get("payload", {}).get("operation") == "commit":
                raise aiohttp.ClientConnectionError("interrupted")
            return await request(method, path, **kwargs)

        with (
            patch.object(client, "_request", side_effect=interrupt),
            self.assertRaises(aiohttp.ClientConnectionError),
        ):
            await client.async_pair(self.admin)
        with (
            patch("engine.pairing.time.time", return_value=time.time() + 301),
            self.assertRaises(PairingError),
        ):
            await self.client().async_pair()
        await self.restart_engine(enabled=True)
        await self.client().async_pair(self.admin)

    async def test_revocation_survives_restart_and_cannot_replay_commit(self):
        client = self.client()
        active = await client.async_pair(self.admin)
        transaction_id = next(iter(self.server.pairing_store._transactions))
        await client.async_remove()
        await self.restart_engine()
        with self.assertRaises(PairingError):
            await self.client().async_protocol(active)
        self.assertFalse(
            self.server.pairing_store.commit_transaction(
                transaction_id,
                active["installation_id"],
                base64.b64decode(active["access_key"]),
            )
        )
        self.assertEqual(self.journal.read()["state"], "removed")

    async def test_offline_unpair_is_journaled_and_retried_before_setup(self):
        active = await self.client().async_pair(self.admin)
        client = self.client()
        with (
            patch.object(
                client, "_request", side_effect=aiohttp.ClientConnectionError("offline")
            ),
            self.assertRaises(aiohttp.ClientConnectionError),
        ):
            await client.async_remove()
        self.assertTrue(self.journal.read()["removing"])
        with self.assertRaises(PairingError):
            await self.client().async_pair()
        self.assertEqual(self.journal.read()["state"], "removed")
        with self.assertRaises(PairingError):
            await self.client().async_protocol(active)
