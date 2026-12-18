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
from custom_components.adaptive_home_intelligence.options_flow import AHIOptionsFlow
from homeassistant.data_entry_flow import InvalidData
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


async def suggestions_with_handler(hass, entry):
    handler = AHIOptionsFlow()
    with patch(
        "custom_components.adaptive_home_intelligence.config_flow.AHIConfigFlow.async_get_options_flow",
        return_value=handler,
    ):
        result = await suggestions(hass, entry)
    return result, handler


async def test_scanning_requires_explicit_permission(hass, entry):
    with patch.object(
        type(hass.states),
        "async_all",
        autospec=True,
        side_effect=type(hass.states).async_all,
    ) as scan:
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
        scan.assert_called_once_with(hass.states, "sensor")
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
    assert result["step_id"] == "energy_roles"
    assert result["data_schema"]({}) == {"role": "unspecified"}
    assert entry.options[CONF_ENERGY_SOURCES] == previous
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"role": "house_consumption"}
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
        {
            "entity_id": POWER,
            "device_class": "power",
            "unit": "W",
            "role": "house_consumption",
        }
    ]
    assert entry.options["unrelated_option"] == "keep"
    assert "Private meter name" not in json.dumps(dict(entry.options))
    assert "123.456" not in json.dumps(dict(entry.options))


async def test_forged_and_oversized_selections_cannot_be_authorized(hass, entry):
    result, handler = await suggestions_with_handler(hass, entry)
    for payload in [
        {"power_sensors": ["sensor.not_suggested"]},
        {"power_sensors": [ENERGY]},
    ]:
        with pytest.raises(InvalidData):
            await hass.config_entries.options.async_configure(
                result["flow_id"], payload
            )
        assert CONF_ENERGY_SOURCES not in entry.options
        rejected = await handler.async_step_energy_select(payload)
        assert rejected["errors"]["base"] == "invalid_selection"
    for payload, error in [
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
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"role": "unspecified"}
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


async def test_report_does_not_scan_or_read_unapproved_sources(hass, entry):
    hass.states.async_set(POWER, "123.456", ATTRIBUTES)
    with (
        patch.object(
            type(hass.states),
            "async_all",
            autospec=True,
            side_effect=type(hass.states).async_all,
        ) as scan,
        patch.object(
            type(hass.states), "get", autospec=True, side_effect=type(hass.states).get
        ) as lookup,
    ):
        result = await open_step(hass, entry, "energy_report")
        assert result["type"] == "menu"
        assert "123.456" not in result["description_placeholders"]["report"]
        assert POWER not in result["description_placeholders"]["report"]
        assert not any(call.args[1:] == (POWER,) for call in lookup.call_args_list)
        scan.assert_not_called()


async def test_roles_are_explicit_and_saved_only_after_final_confirmation(hass, entry):
    result, handler = await suggestions_with_handler(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"power_sensors": [POWER], "energy_sensors": [ENERGY]}
    )
    assert result["step_id"] == "energy_roles"
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"], {"role": "inferred_from_name"}
        )
    rejected = await handler.async_step_energy_roles({"role": "inferred_from_name"})
    assert rejected["errors"]["base"] == "invalid_role"
    assert CONF_ENERGY_SOURCES not in entry.options
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"role": "pv_generation"}
    )
    assert result["step_id"] == "energy_roles"
    assert result["description_placeholders"]["current"] == "2"
    assert CONF_ENERGY_SOURCES not in entry.options
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"role": "individual_device"}
    )
    assert result["step_id"] == "energy_confirm"
    assert CONF_ENERGY_SOURCES not in entry.options
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"allow_observation": True}
    )
    assert result["type"] == "create_entry"
    assert [source["role"] for source in entry.options[CONF_ENERGY_SOURCES]] == [
        "pv_generation",
        "individual_device",
    ]


async def test_report_shows_only_approved_snapshot_and_never_saves_values(hass, entry):
    sources = [
        {
            "entity_id": POWER,
            "device_class": "power",
            "unit": "W",
            "role": "house_consumption",
        }
    ]
    hass.config_entries.async_update_entry(
        entry, options={CONF_ENERGY_SOURCES: sources}
    )
    hass.states.async_set(POWER, "123.456", ATTRIBUTES)
    hass.states.async_set("sensor.not_approved", "888.888", ATTRIBUTES)
    result = await open_step(hass, entry, "energy_report")
    report = result["description_placeholders"]["report"]
    assert "123.456" in report
    assert hass.states.get(POWER).last_reported.isoformat() in report
    assert "888.888" not in report
    assert "sensor.not_approved" not in report
    assert "house_consumption" not in report  # Roles are translated for the UI.
    hass.states.async_set(POWER, "invalid <private text>", ATTRIBUTES)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "energy_report"}
    )
    report = result["description_placeholders"]["report"]
    assert "invalid <private text>" not in report
    assert "123.456" not in report
    assert "Invalid numeric reading" in report
    assert entry.options[CONF_ENERGY_SOURCES] == sources
    assert "123.456" not in json.dumps(dict(entry.options))
    result = await open_step(hass, entry, "energy_clear")
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm_clear": True}
    )
    result = await open_step(hass, entry, "energy_report")
    assert POWER not in result["description_placeholders"]["report"]


async def test_report_roles_and_advice_are_translated_to_german(hass, entry):
    hass.config.language = "de"
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_ENERGY_SOURCES: [
                {
                    "entity_id": POWER,
                    "device_class": "power",
                    "unit": "W",
                    "role": "pv_generation",
                },
            ]
        },
    )
    hass.states.async_set(POWER, "10", ATTRIBUTES)
    result = await open_step(hass, entry, "energy_report")
    report = result["description_placeholders"]["report"]
    assert "PV-Erzeugung" in report
    assert "Nächster Schritt" in report
    assert "pv_generation" not in report


async def test_dashboard_scopes_and_admin(hass, entry):
    from unittest.mock import Mock

    from custom_components.adaptive_home_intelligence import dashboard
    from homeassistant.exceptions import Unauthorized

    hass.data[DOMAIN] = {entry.entry_id: object()}
    hass.states.async_set(POWER, "42", ATTRIBUTES)
    connection = Mock()
    connection.user.is_admin = False
    with pytest.raises(Unauthorized):
        dashboard.snapshot(hass, connection, {"id": 1})
    with pytest.raises(Unauthorized):
        dashboard.compare(hass, connection, {"id": 2})
    connection.user.is_admin = True

    def sources():
        dashboard.snapshot(hass, connection, {"id": 3})
        return connection.send_result.call_args.args[1][0]["sources"]

    assert sources() == []
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_ENERGY_SOURCES: [
                {"entity_id": POWER, "device_class": "power", "unit": "W"}
            ]
        },
    )
    assert sources()[0]["value"] == "42"
    assert "Private meter" not in json.dumps(sources())
    hass.states.async_set(POWER, "43", {**ATTRIBUTES, "unit_of_measurement": "kW"})
    assert sources()[0]["value"] is None
    hass.config_entries.async_update_entry(entry, options={})
    assert sources() == []
    hass.data[DOMAIN].clear()
    dashboard.snapshot(hass, connection, {"id": 4})
    connection.send_result.assert_called_with(4, [])


async def test_daily_permission_and_revocation(hass, entry):
    from inspect import unwrap
    from unittest.mock import Mock

    from custom_components.adaptive_home_intelligence import dashboard

    hass.data[DOMAIN] = {entry.entry_id: object()}
    hass.states.async_set(
        ENERGY, "120", {"device_class": "energy", "unit_of_measurement": "kWh"}
    )
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_ENERGY_SOURCES: [
                {"entity_id": ENERGY, "unit": "kWh", "device_class": "energy"}
            ]
        },
    )
    connection = Mock()
    message = {
        "id": 1,
        "entry": entry.entry_id,
        "source": ENERGY,
        "unit": "kWh",
        "allow_history": True,
    }

    async def revoke(*args):
        hass.config_entries.async_update_entry(entry, options={})
        return {"yesterday": 100}

    handler = unwrap(dashboard.compare)
    proxy = Mock(data=hass.data, config_entries=hass.config_entries, states=hass.states)
    proxy.config.components = {"recorder"}
    with patch.object(dashboard, "daily_statistics", side_effect=revoke) as query:
        for invalid in [
            {"source": POWER},
            {"source": "sensor.other"},
            {"unit": "Wh"},
            {"allow_history": False},
        ]:
            await handler(proxy, connection, {**message, **invalid})
            connection.send_result.assert_called_with(1, None)
        query.assert_not_awaited()
        await handler(proxy, connection, message)
        query.assert_awaited_once()
        connection.send_result.assert_called_with(1, None)
        assert dashboard.BUSY not in hass.data


async def test_panel_registration_and_last_unload(hass):
    from custom_components.adaptive_home_intelligence import dashboard
    from homeassistant.components import frontend

    hass.data[dashboard.REGISTERED] = False
    hass.data[DOMAIN] = {"first": object()}
    await dashboard.async_show_dashboard(hass)
    assert frontend.async_panel_exists(hass, dashboard.PANEL)
    dashboard.hide_dashboard(hass)
    assert frontend.async_panel_exists(hass, dashboard.PANEL)
    hass.data[DOMAIN].clear()
    dashboard.hide_dashboard(hass)
    assert not frontend.async_panel_exists(hass, dashboard.PANEL)


async def test_daily_query_is_limited_to_one_meter_and_two_days(hass):
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from custom_components.adaptive_home_intelligence import dashboard
    from homeassistant.components.recorder.statistics import statistics_during_period

    end = datetime(2026, 1, 3, tzinfo=UTC)
    first = datetime(2026, 1, 1, tzinfo=UTC)
    rows = [{"end": first.timestamp() + i * 300, "sum": 100 + i} for i in range(577)]
    executor = AsyncMock(return_value={ENERGY: rows})
    meter = SimpleNamespace(entity_id=ENERGY)
    with (
        patch(
            "homeassistant.components.recorder.get_instance",
            return_value=SimpleNamespace(async_add_executor_job=executor),
        ),
        patch.object(dashboard.dt_util, "now", return_value=end),
    ):
        result = await dashboard.daily_statistics(hass, meter)
    executor.assert_awaited_once_with(
        statistics_during_period,
        hass,
        datetime(2025, 12, 31, 23, 55, tzinfo=UTC),
        end,
        {ENERGY},
        "5minute",
        None,
        {"sum"},
    )
    assert result["yesterday"] == result["before"] == 288
    assert result["difference"] == 0
