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
