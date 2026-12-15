import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.pairing import PAIRING_TTL_SECONDS, PairingStore


class PairingTests(unittest.TestCase):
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
        with patch("engine.pairing.time.time", return_value=100.0 + PAIRING_TTL_SECONDS):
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


def base64_key(key: bytes) -> str:
    import base64

    return base64.b64encode(key).decode("ascii")


if __name__ == "__main__":
    unittest.main()
