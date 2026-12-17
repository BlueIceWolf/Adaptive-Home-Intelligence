import unittest

from engine.health import health_response


class HealthTests(unittest.TestCase):
    def test_public_response_contains_only_health_and_versions(self):
        self.assertEqual(
            health_response(),
            {
                "status": "ok",
                "engine_version": "0.1.0-alpha.1",
                "protocol": {"major": 1, "minor": 0},
            },
        )

    def test_response_is_independent(self):
        response = health_response()
        response["status"] = "changed"
        self.assertEqual(health_response()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
