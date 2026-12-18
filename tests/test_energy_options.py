import asyncio
import json
from unittest.mock import patch

import pytest
from custom_components.adaptive_home_intelligence.const import (
    CONF_CERTIFICATE_FINGERPRINT,
    CONF_ENGINE_ID,
    CONF_INSTALLATION_ID,
    CONF_URL,
    DOMAIN,
)
from custom_components.adaptive_home_intelligence.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.adaptive_home_intelligence.energy import CONF_ENERGY_SOURCES
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")
POWER = "sensor.energy_test_power"
ENERGY = "sensor.energy_test_total"
ATTRIBUTES = {
    "device_class": "power",
    "unit_of_measurement": "W",
    "friendly_name": "Private meter name",
}


@pytest.fixture
def entry(hass):
    result = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={
            CONF_URL: "https://engine.local:8443",
            CONF_ENGINE_ID: "options-test-engine",
            CONF_INSTALLATION_ID: "options-test-core",
            CONF_CERTIFICATE_FINGERPRINT: "00" * 32,
        },
        options={"unrelated_option": "keep"},
    )
    result.add_to_hass(hass)
    return result


async def open_step(hass, entry, step):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "menu"
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def suggestions(hass, entry):
    hass.states.async_set(POWER, "123.456", ATTRIBUTES)
    hass.states.async_set(
        ENERGY, "2000.5", {"device_class": "energy", "unit_of_measurement": "kWh"}
    )
    result = await open_step(hass, entry, "energy_consent")
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"allow_scan": True}
    )


async def test_scanning_requires_explicit_permission(hass, entry):
    with patch.object(hass.states, "async_all", wraps=hass.states.async_all) as scan:
        result = await open_step(hass, entry, "energy_consent")
        scan.assert_not_called()
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"allow_scan": False}
        )
        assert result["errors"]["base"] == "permission_required"
        scan.assert_not_called()
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"allow_scan": True}
        )
        scan.assert_called_once_with("sensor")
        assert result["step_id"] == "energy_select"
        assert result["errors"]["base"] == "no_candidates"
    assert CONF_ENERGY_SOURCES not in entry.options


async def test_selection_is_not_saved_before_final_confirmation(hass, entry):
    previous = [{"entity_id": ENERGY, "device_class": "energy", "unit": "kWh"}]
    hass.config_entries.async_update_entry(
        entry, options={CONF_ENERGY_SOURCES: previous, "unrelated_option": "keep"}
    )
    result = await suggestions(hass, entry)
    assert result["description_placeholders"]["found"] == "2"
    schema = result["data_schema"]
    assert schema({}) == {"power_sensors": [], "energy_sensors": []}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"power_sensors": [POWER]}
    )
    assert result["step_id"] == "energy_confirm"
    assert entry.options[CONF_ENERGY_SOURCES] == previous
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"allow_observation": False}
    )
    assert result["errors"]["base"] == "permission_required"
    assert entry.options[CONF_ENERGY_SOURCES] == previous
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"allow_observation": True}
    )
    assert result["type"] == "create_entry"
    assert entry.options[CONF_ENERGY_SOURCES] == [
        {"entity_id": POWER, "device_class": "power", "unit": "W"}
    ]
    assert entry.options["unrelated_option"] == "keep"
    assert "Private meter name" not in json.dumps(dict(entry.options))
    assert "123.456" not in json.dumps(dict(entry.options))


async def test_forged_and_oversized_selections_cannot_be_authorized(hass, entry):
    result = await suggestions(hass, entry)
    for payload, error in [
        ({"power_sensors": ["sensor.not_suggested"]}, "invalid_selection"),
        ({"power_sensors": [ENERGY]}, "invalid_selection"),
        ({"power_sensors": [POWER, POWER]}, "invalid_selection"),
        ({"power_sensors": [POWER] * 17}, "too_many_sources"),
        ({}, "empty_selection"),
    ]:
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], payload
        )
        assert result["errors"]["base"] == error
        assert CONF_ENERGY_SOURCES not in entry.options


async def test_changed_metadata_requires_review_before_saving(hass, entry):
    result = await suggestions(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"power_sensors": [POWER]}
    )
    hass.states.async_set(POWER, "0.1", dict(ATTRIBUTES, unit_of_measurement="kW"))
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"allow_observation": True}
    )
    assert result["step_id"] == "energy_changed"
    assert CONF_ENERGY_SOURCES not in entry.options
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["step_id"] == "energy_select"


async def test_connection_options_preserve_approved_selection(hass, entry):
    sources = [{"entity_id": POWER, "device_class": "power", "unit": "W"}]
    hass.config_entries.async_update_entry(
        entry, options={CONF_ENERGY_SOURCES: sources}
    )
    result = await open_step(hass, entry, "connection")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_URL: "https://new-engine.local:8443"}
    )
    assert result["type"] == "create_entry"
    assert entry.data[CONF_URL] == "https://new-engine.local:8443"
    assert entry.options[CONF_ENERGY_SOURCES] == sources


async def test_selected_status_lifecycle_and_diagnostics(hass, entry):
    sources = [{"entity_id": POWER, "device_class": "power", "unit": "W"}]
    hass.config_entries.async_update_entry(
        entry, options={CONF_ENERGY_SOURCES: sources}
    )
    hass.states.async_set(POWER, "123.456", ATTRIBUTES)
    with patch(
        "custom_components.adaptive_home_intelligence.coordinator.AHIDataUpdateCoordinator._async_update_data",
        return_value={"engine_version": "test", "protocol": {"major": 1, "minor": 0}},
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        entity_id = er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}-energy-selection"
        )
        assert entity_id is not None
        state = hass.states.get(entity_id)
        assert state.state == "ready"
        assert state.attributes["selected"] == state.attributes["ready"] == 1
        diagnostics = await async_get_config_entry_diagnostics(hass, entry)
        assert diagnostics["energy_selection"]["ready"] == 1
        assert POWER not in json.dumps(diagnostics)
        assert "123.456" not in json.dumps(diagnostics)
        assert "Private meter name" not in json.dumps(diagnostics)
        hass.states.async_set(POWER, "unavailable", ATTRIBUTES)
        await asyncio.sleep(1.05)
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == "no_valid_readings"
        # Queue another refresh before removal; unloading must cancel it.
        hass.states.async_set(POWER, "100", ATTRIBUTES)
        await hass.async_block_till_done()
        result = await open_step(hass, entry, "energy_clear")
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"confirm_clear": False}
        )
        assert CONF_ENERGY_SOURCES in entry.options
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"confirm_clear": True}
        )
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        await asyncio.sleep(1.05)
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == "disabled"
        assert CONF_ENERGY_SOURCES not in entry.options
        hass.states.async_set(POWER, "200", ATTRIBUTES)
        await asyncio.sleep(1.05)
        assert hass.states.get(entity_id).state == "disabled"
        assert await hass.config_entries.async_unload(entry.entry_id)
