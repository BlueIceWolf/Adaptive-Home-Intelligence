"""Admin-only snapshots for the local AHI panel."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import probatio
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import CORE_VERSION, DOMAIN
from .energy import CONF_ENERGY_SOURCES, UNITS, inspect_sources
from .insights import boundaries, compare_days, recommendations, warnings

PANEL = "ahi-energy"
PATH = f"/{DOMAIN}/energy-panel.js"
REGISTERED = f"{DOMAIN}_panel"
BUSY = f"{DOMAIN}_comparison"


async def async_setup_dashboard(hass: HomeAssistant) -> None:
    if not {"frontend", "websocket_api"} <= hass.config.components:
        return
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                PATH, str(Path(__file__).with_name("energy-panel.js")), False
            )
        ]
    )
    websocket_api.async_register_command(hass, snapshot)
    websocket_api.async_register_command(hass, compare)
    hass.data[REGISTERED] = False


async def async_show_dashboard(hass: HomeAssistant) -> None:
    if hass.data.get(REGISTERED) is not False or frontend.async_panel_exists(
        hass, PANEL
    ):
        return
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL,
        webcomponent_name="ahi-energy-panel",
        sidebar_title="AHI Energy",
        sidebar_icon="mdi:lightning-bolt-outline",
        module_url=f"{PATH}?v={CORE_VERSION}",
        require_admin=True,
    )
    hass.data[REGISTERED] = True


@callback
def hide_dashboard(hass: HomeAssistant) -> None:
    if hass.data.get(REGISTERED) and not hass.data.get(DOMAIN):
        frontend.async_remove_panel(hass, PANEL)
        hass.data[REGISTERED] = False


def _reports(hass, entry_id):
    if entry_id not in hass.data.get(DOMAIN, {}):
        return []
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        return []
    try:
        return inspect_sources(
            entry.options.get(CONF_ENERGY_SOURCES, []), hass.states.get
        )
    except ValueError:
        return []


@websocket_api.websocket_command({probatio.Required("type"): f"{DOMAIN}/snapshot"})
@websocket_api.require_admin
@callback
def snapshot(hass, connection, msg):
    groups = []
    for entry_id in hass.data.get(DOMAIN, {}):
        reports = _reports(hass, entry_id)
        groups.append(
            {
                "entry": entry_id,
                "tips": recommendations(reports),
                "sources": [
                    {
                        "id": r.entity_id,
                        "unit": r.unit,
                        "value": r.value,
                        "role": r.role,
                        "status": r.status,
                        "warnings": warnings(r, reports),
                        "meter": r.unit in UNITS["energy"],
                        "reported": r.last_reported,
                    }
                    for r in reports
                ],
            }
        )
    connection.send_result(msg["id"], groups)


def _meter(hass, msg):
    return next(
        (
            r
            for r in _reports(hass, msg["entry"])
            if r.entity_id == msg["source"]
            and r.unit == msg["unit"]
            and r.unit in UNITS["energy"]
            and r.status == "ready"
        ),
        None,
    )


async def daily_statistics(hass, meter):
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.statistics import statistics_during_period

    bounds = boundaries(dt_util.now())
    data = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        datetime.fromtimestamp(bounds[0] - 300, UTC),
        datetime.fromtimestamp(bounds[2], UTC),
        {meter.entity_id},
        "5minute",
        None,
        {"sum"},
    )
    result = compare_days(data.get(meter.entity_id, []), bounds)
    if result:
        result["dates"] = [
            dt_util.as_local(datetime.fromtimestamp(t, UTC)).date().isoformat()
            for t in bounds[:2]
        ]
    return result


@websocket_api.websocket_command(
    {
        probatio.Required("type"): f"{DOMAIN}/compare",
        probatio.Required("entry"): str,
        probatio.Required("source"): str,
        probatio.Required("unit"): str,
        probatio.Required("allow_history"): True,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def compare(hass, connection, msg):
    meter = _meter(hass, msg)
    if (
        msg.get("allow_history") is not True
        or not meter
        or "recorder" not in hass.config.components
    ):
        connection.send_result(msg["id"], None)
        return
    if hass.data.get(BUSY):
        connection.send_error(msg["id"], "busy", "Retry later")
        return
    hass.data[BUSY] = True
    try:
        async with asyncio.timeout(15):
            result = await daily_statistics(hass, meter)
    except (TimeoutError, HomeAssistantError, ValueError, OSError):
        result = None
    finally:
        hass.data.pop(BUSY, None)
    if _meter(hass, msg) is None:
        result = None
    connection.send_result(msg["id"], result)
