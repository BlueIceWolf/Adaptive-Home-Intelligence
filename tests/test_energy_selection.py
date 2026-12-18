import importlib
import sys
import types
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

package = types.ModuleType("ahi_energy_tests")
package.__path__ = [
    str(
        Path(__file__).parents[1]
        / "integration/custom_components/adaptive_home_intelligence"
    )
]
sys.modules[package.__name__] = package
energy = importlib.import_module(package.__name__ + ".energy")


class MetadataOnly:
    def __init__(self, entity_id, device_class="power", unit="W"):
        self.entity_id = entity_id
        self.attributes = {
            "device_class": device_class,
            "unit_of_measurement": unit,
            "friendly_name": "Test meter",
            "private_attribute": "not exported",
        }

    @property
    def state(self):
        raise AssertionError(
            "Reading used before authorization or after metadata change"
        )


def scope(entity_id="sensor.power", device_class="power", unit="W"):
    return {"entity_id": entity_id, "device_class": device_class, "unit": unit}


def reading(value="125.25", entity_id="sensor.power", device_class="power", unit="W"):
    item = MetadataOnly(entity_id, device_class, unit)
    return SimpleNamespace(entity_id=entity_id, attributes=item.attributes, state=value)


def test_discovery_uses_metadata_without_readings_or_name_guessing():
    candidates, total = energy.discover_candidates(
        [
            MetadataOnly("sensor.power"),
            MetadataOnly("sensor.energy", "energy", "kWh"),
            MetadataOnly("sensor.house_power", "temperature", "W"),
            MetadataOnly("sensor.no_type", None, "W"),
            MetadataOnly("binary_sensor.power"),
            MetadataOnly("sensor.unsupported", "power", "kWh"),
        ]
    )
    assert total == 2
    assert {candidate.device_class for candidate in candidates} == {"power", "energy"}
    assert all("private_attribute" not in candidate.scope() for candidate in candidates)


def test_discovery_is_bounded_and_keeps_previously_approved_sources_visible():
    candidates, total = energy.discover_candidates(
        [MetadataOnly(f"sensor.power_{number:04d}") for number in range(250)],
        ["sensor.power_0249"],
    )
    assert total == 250
    assert len(candidates) == energy.MAX_CANDIDATES
    assert candidates[0].entity_id == "sensor.power_0249"
    assert len({candidate.entity_id for candidate in candidates}) == len(candidates)


@pytest.mark.parametrize(
    "value",
    [
        None,
        "sensor.power",
        [scope()] * 2,
        [dict(scope(), extra="not allowed")],
        [scope(unit="kWh")],
        [scope(entity_id="light.power")],
        [scope(entity_id="sensor.bad id")],
        [scope(entity_id=f"sensor.power_{i}") for i in range(17)],
    ],
)
def test_invalid_scopes_fail_closed_without_any_state_lookup(value):
    lookup = Mock(side_effect=AssertionError("Unauthorized state lookup"))
    assert energy.selection_status(value, lookup).state == "invalid_configuration"
    lookup.assert_not_called()


def test_empty_selection_does_not_read_sensors():
    lookup = Mock()
    assert energy.selection_status([], lookup).state == "disabled"
    lookup.assert_not_called()


def test_only_confirmed_sources_are_read_and_no_values_are_exported():
    lookup = Mock(return_value=reading())
    status = energy.selection_status([scope()], lookup)
    lookup.assert_called_once_with("sensor.power")
    assert status.state == "ready"
    assert status.ready == status.selected == 1
    assert set(status.as_dict()) == {
        "state",
        "selected",
        "ready",
        "missing",
        "unavailable",
        "changed",
        "invalid",
    }
    assert "125.25" not in str(status.as_dict())
    assert "sensor.power" not in str(status.as_dict())


def test_metadata_change_is_detected_before_reading_the_value():
    status = energy.selection_status(
        [scope()], lambda _: MetadataOnly("sensor.power", unit="kW")
    )
    assert status.state == "no_valid_readings"
    assert status.changed == 1


@pytest.mark.parametrize("value", ["unknown", "unavailable"])
def test_unknown_values_are_not_replaced_with_zero(value):
    status = energy.selection_status([scope()], lambda _: reading(value))
    assert status.unavailable == 1
    assert status.ready == 0


@pytest.mark.parametrize(
    "value", ["NaN", "Infinity", "-Infinity", "not a number", "9" * 65]
)
def test_invalid_numeric_values_are_rejected(value):
    status = energy.selection_status([scope()], lambda _: reading(value))
    assert status.invalid == 1
    assert status.ready == 0


def test_partial_selection_distinguishes_missing_unavailable_and_invalid_sources():
    sources = [scope(entity_id=f"sensor.meter_{i}") for i in range(4)]
    states = {
        "sensor.meter_0": reading("-25", "sensor.meter_0"),
        "sensor.meter_1": reading("unknown", "sensor.meter_1"),
        "sensor.meter_2": reading("NaN", "sensor.meter_2"),
    }
    status = energy.selection_status(sources, states.get)
    assert status.state == "partial"
    assert status.ready == status.unavailable == status.invalid == status.missing == 1


@pytest.mark.parametrize("role", list(energy.ENERGY_ROLES))
def test_explicit_roles_are_preserved_without_changing_readings(role):
    source = dict(scope(), role=role)
    assert energy.load_sources([source]) == [source]
    result = energy.inspect_sources([source], lambda _: reading("-12.5"))[0]
    assert result.role == role
    assert result.value == "-12.5"
    assert result.status == "ready"


@pytest.mark.parametrize("role", ["guessed", None, True, [], {}])
def test_invalid_roles_fail_closed_before_reading_any_source(role):
    lookup = Mock(side_effect=AssertionError("Unauthorized value lookup"))
    status = energy.selection_status([dict(scope(), role=role)], lookup)
    assert status.state == "invalid_configuration"
    lookup.assert_not_called()


def test_old_scopes_without_roles_remain_compatible():
    assert energy.load_sources([scope()]) == [scope()]
    report = energy.inspect_sources([scope()], lambda _: reading())[0]
    assert report.role == "unspecified"


def test_report_uses_last_reported_rather_than_last_changed():
    state = reading()
    state.last_reported = datetime(2026, 12, 18, 12, 30, tzinfo=UTC)
    state.last_changed = state.last_reported - timedelta(days=2)
    report = energy.inspect_sources([scope()], lambda _: state)[0]
    assert report.last_reported == state.last_reported.isoformat()
    assert state.last_changed.isoformat() != report.last_reported


def test_report_does_not_invent_a_timestamp():
    state = reading()
    state.last_changed = datetime(2026, 12, 18, tzinfo=UTC)
    assert energy.inspect_sources([scope()], lambda _: state)[0].last_reported is None
    state.last_reported = datetime(2026, 12, 18)
    assert energy.inspect_sources([scope()], lambda _: state)[0].last_reported is None


def test_report_does_not_echo_invalid_readings_or_private_attributes():
    source = dict(scope(), role="grid_exchange")
    state = reading("<script>not a number</script>")
    report = energy.inspect_sources([source], lambda _: state)[0]
    assert report.status == "invalid"
    assert report.value is None
    assert "private_attribute" not in str(report)
    assert "<script>" not in str(report)
    assert "Test meter" not in str(report)
    summary = energy.selection_status([source], lambda _: state).as_dict()
    assert "role" not in summary
    assert source["entity_id"] not in str(summary)


def test_reading_format_is_numeric_and_no_total_is_calculated():
    reports = energy.inspect_sources(
        [scope(entity_id="sensor.one"), scope(entity_id="sensor.two")],
        lambda entity_id: reading(
            "1_2" if entity_id == "sensor.one" else "20", entity_id
        ),
    )
    formatter = importlib.import_module(package.__name__ + ".energy_report")
    text = formatter.format_energy_report(reports, lambda group, key: f"{group}:{key}")
    assert "`12`" in text and "`20`" in text
    assert "`32`" not in text
    assert "energy_advice:assign_role" in text


@pytest.mark.parametrize(
    "status", ["ready", "missing", "unavailable", "changed", "invalid"]
)
def test_report_has_a_concrete_next_step_for_every_status(status):
    formatter = importlib.import_module(package.__name__ + ".energy_report")
    report = energy.EnergySourceReport("sensor.power", "pv_generation", "W", status)
    text = formatter.format_energy_report([report], lambda group, key: f"{group}:{key}")
    assert f"energy_advice:{status}" in text
    assert "energy_report_field:next_step" in text


def test_report_escapes_untrusted_metadata():
    formatter = importlib.import_module(package.__name__ + ".energy_report")
    report = energy.inspect_sources(
        [scope()],
        lambda _: MetadataOnly("sensor.power", unit="<img src=x>`\n"),
    )[0]
    text = formatter.format_energy_report([report], lambda group, key: f"{group}:{key}")
    assert report.status == "changed"
    assert "<img" not in text
    assert "&lt;img" in text
    assert "energy_advice:changed" in text


insights = importlib.import_module(package.__name__ + ".insights")


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("grid_power", "grid_exchange"),
        ("netzbezug", "grid_import"),
        ("pv_power", "pv_generation"),
        ("hausverbrauch", "house_consumption"),
        ("netz_einspeisung", "grid_export"),
        ("plug", "individual_device"),
        ("grid_import_export", "unspecified"),
        ("pv_grid", "unspecified"),
        ("solar_forecast", "unspecified"),
        ("battery_power", "unspecified"),
        ("other", "unspecified"),
    ],
)
def test_role_hints_use_only_unambiguous_metadata(name, expected):
    candidate = energy.discover_candidates([MetadataOnly("sensor." + name)])[0][0]
    assert insights.suggest_role(candidate) == expected


def test_overlap_is_dimension_aware_and_signed_exchange_is_normal():
    grid = energy.EnergySourceReport("sensor.net", "grid_exchange", "W", "ready", "-10")
    buy = energy.EnergySourceReport("sensor.buy", "grid_import", "kW", "ready", "-10")
    total = energy.EnergySourceReport(
        "sensor.total", "grid_import", "kWh", "ready", "100"
    )
    items = [grid, buy, total]
    assert insights.warnings(grid, items) == ["overlap"]
    assert insights.warnings(buy, items) == ["negative", "overlap"]
    assert insights.warnings(total, items) == []
    assert insights.recommendations(items) == ["house", "pv"]
    assert set(insights.recommendations([])) == {"grid", "house", "meter", "pv"}


@pytest.mark.parametrize("hours", [23, 24, 25])
def test_complete_local_days_and_gaps(hours):
    bounds = (0, 86400, 86400 + hours * 3600)
    rows = [{"end": i, "sum": i / 3600 + 500} for i in range(0, bounds[2] + 1, 300)]
    assert insights.compare_days(rows, bounds) == {
        "before": 24,
        "yesterday": hours,
        "difference": hours - 24,
    }
    assert insights.compare_days(rows[1:], bounds) is None
    assert insights.compare_days(rows[:-1], bounds) is None
    assert insights.compare_days(rows + [rows[0]], bounds) is None
    rows[2]["sum"] = float("nan")
    assert insights.compare_days(rows, bounds) is None
    del rows[2]
    assert insights.compare_days(rows, bounds) is None


def test_boundaries_follow_local_midnight_with_fractional_offset():
    from datetime import timezone

    now = datetime(2026, 1, 1, 14, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    last = int(datetime(2025, 12, 31, 18, 30, tzinfo=UTC).timestamp())
    assert insights.boundaries(now) == (last - 172800, last - 86400, last)
