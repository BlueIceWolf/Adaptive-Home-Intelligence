import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Protocol

CONF_ENERGY_SOURCES = "energy_sources"
MAX_SELECTED_SOURCES = 16
MAX_CANDIDATES = 200
ENERGY_ROLES = (
    "unspecified",
    "house_consumption",
    "grid_import",
    "grid_export",
    "grid_exchange",
    "pv_generation",
    "individual_device",
)
UNITS = {
    "power": frozenset({"mW", "W", "kW", "MW", "GW", "TW"}),
    "energy": frozenset({"mWh", "Wh", "kWh", "MWh", "GWh", "TWh"}),
}


class SensorMetadata(Protocol):
    entity_id: str
    attributes: Mapping[str, object]


class SensorReading(SensorMetadata, Protocol):
    state: str


@dataclass(frozen=True)
class EnergyCandidate:
    entity_id: str
    name: str
    device_class: str
    unit: str

    @property
    def label(self) -> str:
        return f"{self.name} ({self.entity_id}) | {self.unit}"

    def scope(self) -> dict[str, str]:
        return {
            "entity_id": self.entity_id,
            "device_class": self.device_class,
            "unit": self.unit,
        }


def energy_candidate(
    entity_id: str, attributes: Mapping[str, object]
) -> EnergyCandidate | None:
    if len(entity_id) > 255 or re.fullmatch(r"sensor\.[a-z0-9_]+", entity_id) is None:
        return None
    device_class = attributes.get("device_class")
    unit = attributes.get("unit_of_measurement")
    if not isinstance(device_class, str) or not isinstance(unit, str):
        return None
    if unit not in UNITS.get(device_class, ()):
        return None
    name = attributes.get("friendly_name", entity_id)
    if not isinstance(name, str):
        name = entity_id
    name = "".join(character for character in name if character.isprintable())[:100]
    return EnergyCandidate(entity_id, name or entity_id, device_class, unit)


def discover_candidates(
    states: Iterable[SensorMetadata], preferred_ids: Iterable[str] = ()
) -> tuple[list[EnergyCandidate], int]:
    candidates = {}
    for state in states:
        candidate = energy_candidate(state.entity_id, state.attributes)
        if candidate is not None:
            candidates[candidate.entity_id] = candidate
    preferred = frozenset(preferred_ids)
    ordered = sorted(
        candidates.values(),
        key=lambda candidate: (
            candidate.entity_id not in preferred,
            candidate.entity_id,
        ),
    )
    return ordered[:MAX_CANDIDATES], len(ordered)


def load_sources(value: object) -> list[dict[str, str]]:
    if not isinstance(value, list) or len(value) > MAX_SELECTED_SOURCES:
        raise ValueError("Invalid energy selection")
    result = []
    seen = set()
    for source in value:
        required = {"entity_id", "device_class", "unit"}
        if not isinstance(source, dict) or not required <= source.keys() <= required | {
            "role"
        }:
            raise ValueError("Invalid energy source")
        entity_id = source["entity_id"]
        if not isinstance(entity_id, str) or entity_id in seen:
            raise ValueError("Invalid or repeated energy source")
        candidate = energy_candidate(
            entity_id,
            {
                "device_class": source["device_class"],
                "unit_of_measurement": source["unit"],
            },
        )
        if candidate is None:
            raise ValueError("Unsupported energy source")
        seen.add(entity_id)
        item = candidate.scope()
        if "role" in source:
            role = source["role"]
            if not isinstance(role, str) or role not in ENERGY_ROLES:
                raise ValueError("Invalid energy source role")
            item["role"] = role
        result.append(item)
    return result


@dataclass(frozen=True)
class EnergySelectionStatus:
    state: str = "disabled"
    selected: int = 0
    ready: int = 0
    missing: int = 0
    unavailable: int = 0
    changed: int = 0
    invalid: int = 0

    def as_dict(self) -> dict[str, str | int]:
        return asdict(self)


@dataclass(frozen=True)
class EnergySourceReport:
    entity_id: str
    role: str
    unit: str
    status: str
    value: str | None = None
    reported_unit: str | None = None
    last_reported: str | None = None


def source_matches(
    candidate: EnergyCandidate | None, source: Mapping[str, str]
) -> bool:
    return candidate is not None and candidate.scope() == {
        key: source[key] for key in ("entity_id", "device_class", "unit")
    }


def _last_reported(state: SensorReading) -> str | None:
    reported = getattr(state, "last_reported", None)
    if not isinstance(reported, datetime) or reported.utcoffset() is None:
        return None
    return reported.astimezone(UTC).isoformat()


def inspect_sources(
    sources: object, lookup: Callable[[str], SensorReading | None]
) -> list[EnergySourceReport]:
    approved = load_sources(sources)
    reports = []
    for source in approved:
        details = {
            "entity_id": source["entity_id"],
            "role": source.get("role", "unspecified"),
            "unit": source["unit"],
        }
        state = lookup(source["entity_id"])
        if state is None:
            reports.append(EnergySourceReport(**details, status="missing"))
            continue
        candidate = energy_candidate(state.entity_id, state.attributes)
        if not source_matches(candidate, source):
            unit = state.attributes.get("unit_of_measurement")
            reported_unit = unit[:32] if isinstance(unit, str) else None
            reports.append(
                EnergySourceReport(
                    **details,
                    status="changed",
                    reported_unit=reported_unit,
                )
            )
            continue
        reported = _last_reported(state)
        value = state.state
        if isinstance(value, str) and value in {"unknown", "unavailable"}:
            reports.append(
                EnergySourceReport(
                    **details,
                    status="unavailable",
                    last_reported=reported,
                )
            )
            continue
        number = None
        try:
            if isinstance(value, str) and len(value) <= 64:
                number = Decimal(value)
                if not number.is_finite():
                    number = None
        except (InvalidOperation, ValueError):
            number = None
        reports.append(
            EnergySourceReport(
                **details,
                status="ready" if number is not None else "invalid",
                value=str(number) if number is not None else None,
                reported_unit=candidate.unit,
                last_reported=reported,
            )
        )
    return reports


def selection_status(
    sources: object, lookup: Callable[[str], SensorReading | None]
) -> EnergySelectionStatus:
    try:
        reports = inspect_sources(sources, lookup)
    except ValueError:
        return EnergySelectionStatus(state="invalid_configuration")
    if not reports:
        return EnergySelectionStatus()
    counts = dict.fromkeys(("ready", "missing", "unavailable", "changed", "invalid"), 0)
    for report in reports:
        counts[report.status] += 1
    status = "ready" if counts["ready"] == len(reports) else "partial"
    if not counts["ready"]:
        status = "no_valid_readings"
    return EnergySelectionStatus(state=status, selected=len(reports), **counts)
