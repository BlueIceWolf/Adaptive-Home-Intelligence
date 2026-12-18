import base64
import tempfile
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import aiohttp
import pytest
from custom_components.adaptive_home_intelligence.const import (
    CONF_ACCESS_KEY,
    CONF_CERTIFICATE_FINGERPRINT,
    CONF_ENGINE_ID,
    CONF_INSTALLATION_ID,
    CONF_PAIRING_CODE,
    CONF_URL,
    CORE_VERSION,
    DOMAIN,
)
from custom_components.adaptive_home_intelligence.credentials import get_pairing_client
from custom_components.adaptive_home_intelligence.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from engine.certificates import certificate_fingerprint, ensure_certificate
from engine.identity import load_or_create_engine_id
from engine.pairing import PairingStore
from engine.server import EngineServer, create_tls_context


def _start_engine(
    storage_path: Path,
    certificate: Path,
    private_key: Path,
    admin_code: str,
    engine_id: str,
    port: int = 0,
    pairing_enabled: bool = True,
) -> tuple[EngineServer, Thread]:
    server = EngineServer(
        ("127.0.0.1", port),
        PairingStore(storage_path),
        pairing_codes_enabled=pairing_enabled,
        pairing_admin_code=admin_code if pairing_enabled else None,
        engine_id=engine_id,
    )
    server.socket = create_tls_context(certificate, private_key).wrap_socket(
        server.socket,
        server_side=True,
        do_handshake_on_connect=False,
    )
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


@pytest.mark.asyncio
@pytest.mark.usefixtures("enable_custom_integrations")
async def test_core_config_flow_pairs_over_pinned_tls_and_reconnects(hass):
    with tempfile.TemporaryDirectory() as directory:
        data_directory = Path(directory)
        certificate, private_key = await hass.async_add_executor_job(
            ensure_certificate,
            data_directory / "certificates",
            ["localhost"],
        )
        fingerprint = await hass.async_add_executor_job(
            certificate_fingerprint, certificate
        )
        storage_path = data_directory / "pairings.json"
        engine_id = await hass.async_add_executor_job(
            load_or_create_engine_id, data_directory
        )
        admin_code = "administrator-authorization-code"
        server, thread = await hass.async_add_executor_job(
            _start_engine,
            storage_path,
            certificate,
            private_key,
            admin_code,
            engine_id,
        )
        port = server.server_address[1]
        url = f"https://127.0.0.1:{port}"

        try:
            result = await hass.config_entries.flow.async_init(
                CORE_VERSION,
    DOMAIN,
                context={"source": config_entries.SOURCE_USER},
                data={
                    CONF_URL: url,
                    CONF_CERTIFICATE_FINGERPRINT: fingerprint,
                    CONF_PAIRING_CODE: admin_code,
                },
            )
            assert result["type"] == "create_entry"
            entry = result["result"]
            assert entry.data[CONF_ENGINE_ID] == engine_id
            record = await get_pairing_client(hass, entry.data).load()
            active = record["active"]
            assert len(base64.b64decode(active["access_key"])) == 32
            assert CONF_ACCESS_KEY not in entry.data
            assert record["pending"] is None
            await hass.async_block_till_done()
            states = [
                state
                for state in hass.states.async_all()
                if state.entity_id.startswith(("sensor.", "binary_sensor."))
            ]
            assert len(states) == 10
            assert all(
                state.state not in {"unknown", "unavailable"}
                for state in states
                if "last_connection_error" not in state.entity_id
            )
            assert any(state.state == "0.1.0-alpha.2" for state in states)
            assert any(state.state == CORE_VERSION for state in states)
            assert any(state.state == "1.0" for state in states)

            await hass.async_add_executor_job(server.shutdown)
            thread.join(timeout=2)
            server.server_close()

            restarted, restarted_thread = await hass.async_add_executor_job(
                _start_engine,
                storage_path,
                certificate,
                private_key,
                admin_code,
                engine_id,
                port,
                False,
            )
            try:
                session = async_get_clientsession(hass)
                async with session.get(
                    f"{url}/protocol",
                    headers={
                        "X-AHI-Installation-ID": entry.data[CONF_INSTALLATION_ID],
                        "X-AHI-Access-Key": active["access_key"],
                    },
                    ssl=aiohttp.Fingerprint(bytes.fromhex(fingerprint)),
                    timeout=aiohttp.ClientTimeout(total=5),
                    allow_redirects=False,
                ) as response:
                    assert response.status == 200
                    payload = await response.json()
                    assert payload["engine_id"] == engine_id

                async with session.get(
                    f"{url}/protocol",
                    headers={
                        "X-AHI-Installation-ID": entry.data[CONF_INSTALLATION_ID],
                        "X-AHI-Access-Key": base64.b64encode(b"\0" * 32).decode(),
                    },
                    ssl=aiohttp.Fingerprint(bytes.fromhex(fingerprint)),
                    timeout=aiohttp.ClientTimeout(total=5),
                    allow_redirects=False,
                ) as response:
                    assert response.status == 401
            finally:
                await hass.async_add_executor_job(restarted.shutdown)
                restarted_thread.join(timeout=2)
                restarted.server_close()
        finally:
            if thread.is_alive():
                await hass.async_add_executor_job(server.shutdown)
                thread.join(timeout=2)
                server.server_close()


@pytest.mark.asyncio
@pytest.mark.usefixtures("enable_custom_integrations")
async def test_core_config_flow_rejects_wrong_certificate_fingerprint(hass):
    with tempfile.TemporaryDirectory() as directory:
        data_directory = Path(directory)
        certificate, private_key = await hass.async_add_executor_job(
            ensure_certificate,
            data_directory / "certificates",
            ["localhost"],
        )
        server, thread = await hass.async_add_executor_job(
            _start_engine,
            data_directory / "pairings.json",
            certificate,
            private_key,
            "administrator-authorization-code",
            "test-engine-2",
        )
        port = server.server_address[1]
        try:
            result = await hass.config_entries.flow.async_init(
                CORE_VERSION,
    DOMAIN,
                context={"source": config_entries.SOURCE_USER},
                data={
                    CONF_URL: f"https://127.0.0.1:{port}",
                    CONF_CERTIFICATE_FINGERPRINT: "00" * 32,
                    CONF_PAIRING_CODE: "administrator-authorization-code",
                },
            )
            assert result["type"] == "form"
            assert result["errors"]["base"] == "cannot_connect"
        finally:
            await hass.async_add_executor_job(server.shutdown)
            thread.join(timeout=2)
            server.server_close()


@pytest.mark.asyncio
@pytest.mark.usefixtures("enable_custom_integrations")
async def test_supervisor_discovery_requires_confirming_identity(hass):
    result = await hass.config_entries.flow.async_init(
        CORE_VERSION,
    DOMAIN,
        context={"source": "hassio"},
        data=SimpleNamespace(
            config={
                "host": "ahi-engine.local",
                "port": 8443,
                "engine_id": "discovered-engine",
            }
        ),
    )

    assert result["type"] == "form"
    assert result["step_id"] == "confirm"
    assert result["description_placeholders"]["url"] == (
        "https://ahi-engine.local:8443"
    )


@pytest.mark.asyncio
@pytest.mark.usefixtures("enable_custom_integrations")
async def test_zeroconf_discovery_requires_confirming_identity(hass):
    result = await hass.config_entries.flow.async_init(
        CORE_VERSION,
    DOMAIN,
        context={"source": "zeroconf"},
        data=SimpleNamespace(
            host="ahi-engine.local",
            port=8443,
            properties={"engine_id": "discovered-engine"},
        ),
    )

    assert result["type"] == "form"
    assert result["step_id"] == "confirm"
    assert result["description_placeholders"]["url"] == (
        "https://ahi-engine.local:8443"
    )


@pytest.mark.asyncio
async def test_diagnostics_do_not_export_credentials(hass):
    entry_id = "entry-1"
    hass.data[DOMAIN] = {
        entry_id: SimpleNamespace(
            last_update_success=True,
            last_successful_update=None,
        )
    }
    entry = SimpleNamespace(
        entry_id=entry_id,
        title="AHI Engine",
        domain=DOMAIN,
    )

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    serialized = str(diagnostics)
    assert diagnostics["redacted"] is True
    assert "access_key" not in serialized
    assert "pairing_code" not in serialized
    assert "supervisor_token" not in serialized
