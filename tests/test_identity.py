import os
import tempfile
import unittest
from pathlib import Path

from engine.identity import load_or_create_engine_id


class EngineIdentityTests(unittest.TestCase):
    def test_identity_persists_across_restarts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            first = load_or_create_engine_id(path)
            second = load_or_create_engine_id(path)
            self.assertEqual(first, second)
            if os.name == "posix":
                self.assertEqual(
                    (path / "engine_identity.json").stat().st_mode & 0o777,
                    0o600,
                )

    def test_invalid_persisted_identity_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            identity = Path(directory) / "engine_identity.json"
            identity.write_text('{"engine_id": ""}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Stored Engine identity"):
                load_or_create_engine_id(Path(directory))
