import sys
from importlib.util import find_spec
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "integration"),
)


@pytest.fixture(autouse=True)
def engine_loopback_network(request):
    """Permit real Engine servers while retaining the external-network guard."""
    network_modules = {
        "test_client_protocol",
        "test_config_flow_e2e",
        "test_discovery",
        "test_durable_pairing",
        "test_server",
        "test_tls_e2e",
    }
    if (
        request.module.__name__ in network_modules
        and find_spec("pytest_homeassistant_custom_component") is not None
    ):
        import pytest_socket

        request.getfixturevalue("socket_enabled")
        pytest_socket.socket_allow_hosts(["127.0.0.1", "::1"])
