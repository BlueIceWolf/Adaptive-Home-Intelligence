import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import build_package


class PackageTests(unittest.TestCase):
    def test_local_configuration_and_editor_files_are_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            (source / "translations").mkdir()
            for name in (
                "manifest.json",
                "strings.json",
                "translations/en.json",
                "translations/de.json",
            ):
                (source / name).write_text("{}", encoding="utf-8")
            for name in (
                ".env",
                "credentials.json",
                "options.yaml",
                "server.key",
                "module.pyc",
            ):
                (source / name).write_text("secret", encoding="utf-8")
            names = {
                path.relative_to(source).as_posix()
                for path in build_package.integration_files(source)
            }
            self.assertEqual(
                names,
                {
                    "manifest.json",
                    "strings.json",
                    "translations/en.json",
                    "translations/de.json",
                },
            )

    def test_archive_has_complete_clean_installable_contents(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(build_package, "OUTPUT", Path(directory)):
                archive, digest = build_package.create_integration_package()
                first_archive = archive.read_bytes()
                second_archive, second_digest = (
                    build_package.create_integration_package()
                )

            with zipfile.ZipFile(archive) as package:
                names = set(package.namelist())
                expected_names = {
                    "custom_components/adaptive_home_intelligence/" + name
                    for name in (
                        "__init__.py",
                        "binary_sensor.py",
                        "config_flow.py",
                        "const.py",
                        "coordinator.py",
                        "diagnostics.py",
                        "options_flow.py",
                        "protocol.py",
                        "sensor.py",
                        "url_validation.py",
                        "manifest.json",
                        "strings.json",
                        "translations/en.json",
                        "translations/de.json",
                    )
                }
                expected_names.add("LICENSE")
                self.assertEqual(names, expected_names)
                self.assertIn("LICENSE", names)
                self.assertIn(
                    "custom_components/adaptive_home_intelligence/manifest.json",
                    names,
                )
                self.assertIn(
                    "custom_components/adaptive_home_intelligence/translations/en.json",
                    names,
                )
                self.assertIn(
                    "custom_components/adaptive_home_intelligence/translations/de.json",
                    names,
                )
                self.assertFalse(any("__pycache__" in name for name in names))
                self.assertFalse(any(name.endswith(".pyc") for name in names))
                self.assertFalse(
                    any(
                        name.endswith((".key", ".pem"))
                        or name in {".env", "pairings.json", "config.json"}
                        for name in names
                    )
                )
                self.assertEqual(
                    hashlib.sha256(archive.read_bytes()).hexdigest(), digest
                )
                self.assertEqual(archive, second_archive)
                self.assertEqual(digest, second_digest)
                self.assertEqual(first_archive, second_archive.read_bytes())
            self.assertTrue(Path(f"{archive}.sha256").is_file())


if __name__ == "__main__":
    unittest.main()
