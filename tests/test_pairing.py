import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.pairing import PAIRING_TTL_SECONDS, PairingStore


class PairingTests(unittest.TestCase):
    def test_revocation_cancels_legacy_and_durable_pending_recovery(self):
        store = PairingStore()
        old, new = bytes(range(32)), bytes(reversed(range(32)))
        code, _ = store.create_pairing()
        self.assertTrue(store.consume_pairing(code, "core-1", old))
        code, _ = store.create_pairing()
        legacy = store.prepare_enrollment(code, "core-1", new, replace_existing=True)
        durable = "d" * 43
        self.assertEqual(
            store.prepare_transaction(durable, "core-1", new, "recover"), "prepared"
        )
        self.assertTrue(store.revoke_with_key("core-1", old))
        self.assertFalse(store.store_pending_key(legacy, new))
        self.assertFalse(store.commit_transaction(durable, "core-1", new))
        self.assertFalse(store.authenticate("core-1", old))
        self.assertFalse(store.authenticate("core-1", new))

    def test_recovery_requires_fresh_authorization_and_preserves_old_key_until_commit(
        self,
    ):
        store = PairingStore()
        old_key, new_key = bytes(range(32)), bytes(reversed(range(32)))
        code, _ = store.create_pairing()
        self.assertTrue(store.consume_pairing(code, "core-1", old_key))
        self.assertIsNone(
            store.prepare_enrollment(
                "invalid", "core-1", new_key, replace_existing=True
            )
        )
        code, _ = store.create_pairing()
        self.assertIsNone(store.prepare_enrollment(code, "core-1", new_key))
        transaction = store.prepare_enrollment(
            code, "core-1", new_key, replace_existing=True
        )
        self.assertIsNotNone(transaction)
        self.assertTrue(store.authenticate("core-1", old_key))
        with (
            patch.object(store, "_persist", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            store.store_pending_key(transaction, new_key)
        self.assertTrue(store.authenticate("core-1", old_key))
        self.assertFalse(store.authenticate("core-1", new_key))
        self.assertTrue(store.store_pending_key(transaction, new_key))
        self.assertFalse(store.authenticate("core-1", old_key))
        self.assertTrue(store.authenticate("core-1", new_key))

    def test_failed_enrollment_persistence_rolls_back_transaction(self):
        store = PairingStore()
        code, _ = store.create_pairing()
        key = bytes(range(32))
        with (
            patch.object(store, "_persist", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            store.prepare_enrollment(code, "core-1", key)
        self.assertEqual(store._pending, {})
        transaction = store.prepare_enrollment(code, "core-1", key)
        self.assertTrue(store.store_pending_key(transaction, key))

    def test_staged_pairing_requires_confirmation(self):
        store = PairingStore()
        code, _ = store.create_pairing()
        key = bytes(range(32))
        transaction = store.prepare_enrollment(code, "core-1", key)
        assert transaction is not None
        self.assertFalse(store.authenticate("core-1", key))
        self.assertTrue(store.store_pending_key(transaction, key))
        self.assertTrue(store.authenticate("core-1", key))

    def test_rotation_requires_valid_old_key_and_pairing_code(self):
        store = PairingStore()
        old_code, _ = store.create_pairing()
        old_key = bytes(range(32))
        new_key = bytes(reversed(range(32)))
        self.assertTrue(store.consume_pairing(old_code, "core-1", old_key))
        rotation_code, _ = store.create_pairing()
        transaction_id = store.rotate_key_with_pairing(
            rotation_code, "core-1", old_key, new_key
        )
        self.assertIsNotNone(transaction_id)
        self.assertTrue(
            store.confirm_rotation(transaction_id, "core-1", old_key, new_key)
        )
        self.assertFalse(store.authenticate("core-1", old_key))
        self.assertTrue(store.authenticate("core-1", new_key))

    def test_successful_pairing_and_authentication(self):
        store = PairingStore()
        code, _ = store.create_pairing()
        key = bytes(range(32))

        self.assertTrue(store.consume_pairing(code, "core-1", key))
        self.assertTrue(store.authenticate("core-1", key))

    def test_pairing_code_is_single_use(self):
        store = PairingStore()
        code, _ = store.create_pairing()
        key = bytes(range(32))

        self.assertTrue(store.consume_pairing(code, "core-1", key))
        self.assertFalse(store.consume_pairing(code, "core-2", key))

    def test_invalid_and_expired_pairing_codes_fail(self):
        store = PairingStore()
        key = bytes(range(32))

        with patch("engine.pairing.time.time", return_value=100.0):
            code, _ = store.create_pairing()
        self.assertFalse(store.consume_pairing("invalid", "core-1", key))
        with patch(
            "engine.pairing.time.time", return_value=100.0 + PAIRING_TTL_SECONDS
        ):
            self.assertFalse(store.consume_pairing(code, "core-1", key))

    def test_revoked_and_wrong_keys_fail(self):
        store = PairingStore()
        code, _ = store.create_pairing()
        key = bytes(range(32))

        self.assertTrue(store.consume_pairing(code, "core-1", key))
        self.assertFalse(store.authenticate("core-1", bytes([0]) * 32))
        self.assertTrue(store.revoke("core-1"))
        self.assertFalse(store.authenticate("core-1", key))

    def test_credentials_survive_restart_as_hashes_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pairings.json"
            first = PairingStore(path)
            code, _ = first.create_pairing()
            key = bytes(range(32))
            self.assertTrue(first.consume_pairing(code, "core-1", key))

            stored_text = path.read_text(encoding="utf-8")
            self.assertNotIn(base64_key(key), stored_text)

            restarted = PairingStore(path)
            self.assertTrue(restarted.authenticate("core-1", key))

    def test_pending_enrollment_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pairings.json"
            store = PairingStore(path)
            code, _ = store.create_pairing()
            key = bytes(range(32))
            transaction = store.prepare_enrollment(code, "core-1", key)
            self.assertIsNotNone(transaction)

            restarted = PairingStore(path)
            self.assertTrue(restarted.store_pending_key(transaction, key))
            self.assertTrue(restarted.authenticate("core-1", key))

    def test_pending_rotation_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pairings.json"
            store = PairingStore(path)
            code, _ = store.create_pairing()
            old_key = bytes(range(32))
            new_key = bytes(reversed(range(32)))
            self.assertTrue(store.consume_pairing(code, "core-1", old_key))
            code, _ = store.create_pairing()
            transaction = store.rotate_key_with_pairing(
                code, "core-1", old_key, new_key
            )
            assert transaction is not None

            restarted = PairingStore(path)
            self.assertTrue(
                restarted.confirm_rotation(transaction, "core-1", old_key, new_key)
            )
            self.assertTrue(restarted.authenticate("core-1", new_key))


def base64_key(key: bytes) -> str:
    import base64

    return base64.b64encode(key).decode("ascii")


if __name__ == "__main__":
    unittest.main()
