from pathlib import Path

import yaml

from scripts.build_package import check_versions

ROOT = Path(__file__).resolve().parents[1]


def test_alpha_permissions_versions_and_boot_defaults():
    check_versions()
    app = yaml.safe_load((ROOT / "apps/ahi_engine/config.yaml").read_text())
    assert app["version"] == "0.1.0-alpha.2"
    assert app["homeassistant_api"] is False
    assert app["hassio_api"] is False
    assert app["host_network"] is False
    assert app["privileged"] == []
    assert app["options"]["pairing_enabled"] is False
    assert app["options"]["pairing_code"] == ""
    assert app["schema"]["pairing_code"] == "password"
    assert app["boot"] == "auto"
    assert set(app["arch"]) == {"amd64", "aarch64"}
