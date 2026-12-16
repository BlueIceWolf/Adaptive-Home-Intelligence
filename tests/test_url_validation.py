import importlib.util
import unittest
from pathlib import Path

module_path = (
    Path(__file__).parents[1]
    / "integration"
    / "custom_components"
    / "adaptive_home_intelligence"
    / "url_validation.py"
)
spec = importlib.util.spec_from_file_location("ahi_url_validation", module_path)
if spec is None or spec.loader is None:
    raise RuntimeError("Unable to load URL validation module")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
validate_https_url = module.validate_https_url


class URLValidationTests(unittest.TestCase):
    def test_discovery_formats_ipv6_literal(self):
        self.assertEqual(
            module.discovery_https_url("2001:db8::1", 8443),
            "https://[2001:db8::1]:8443",
        )

    def test_accepts_https_host_port_and_ipv6(self):
        self.assertEqual(
            validate_https_url("https://engine.local:8443"),
            "https://engine.local:8443",
        )
        self.assertEqual(
            validate_https_url("https://[2001:db8::1]:8443"),
            "https://[2001:db8::1]:8443",
        )

    def test_rejects_http_credentials_query_and_paths(self):
        for value in (
            "http://engine.local",
            "https://user:password@engine.local",
            "https://engine.local/api",
            "https://engine.local?port=8443",
            "https://engine.local#fragment",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_https_url(value)
