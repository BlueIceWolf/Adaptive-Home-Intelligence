"""Read-only hints and two completed local days of HA meter statistics."""

import math
import re
from collections.abc import Iterable
from datetime import datetime, timedelta
from decimal import Decimal

from .energy import UNITS, EnergyCandidate, EnergySourceReport


def suggest_role(candidate: EnergyCandidate) -> str:
    words = set(
        re.findall(r"[a-zäöüß]+", f"{candidate.entity_id} {candidate.name}".casefold())
    )
    if words & {
        "battery",
        "batterie",
        "speicher",
        "forecast",
        "prognose",
        "nettoverbrauch",
        "solarthermie",
    }:
        return "unspecified"
    roles = set()
    if words & {"pv", "solar", "photovoltaik", "photovoltaic"}:
        roles.add("pv_generation")
    if words & {"hausverbrauch", "homeconsumption", "household"} or (
        words & {"home", "house", "haus"}
        and words & {"load", "consumption", "verbrauch"}
    ):
        roles.add("house_consumption")
    if words & {"steckdose", "plug", "washer", "waschmaschine", "dishwasher"}:
        roles.add("individual_device")
    grid = words & {"grid", "netz", "netzleistung", "netzaustausch"}
    if words & {"netzbezug", "bezug"} or (grid and "import" in words):
        roles.add("grid_import")
    if words & {"einspeisung", "netzeinspeisung"} or (grid and "export" in words):
        roles.add("grid_export")
    if grid and not roles.intersection({"grid_import", "grid_export"}):
        roles.add("grid_exchange")
    return next(iter(roles)) if len(roles) == 1 else "unspecified"


def warnings(item: EnergySourceReport, reports: list[EnergySourceReport]) -> list[str]:
    hints = []
    power = item.unit in UNITS["power"]
    if item.value is not None:
        value = Decimal(item.value)
        if value < 0 and item.role in {
            "grid_import",
            "grid_export",
            "house_consumption",
            "pv_generation",
        }:
            hints.append("negative")
        if value.copy_abs() >= Decimal("1e16"):
            hints.append("scale")
    if item.role != "unspecified":
        for other in reports:
            if other.entity_id == item.entity_id or power != (
                other.unit in UNITS["power"]
            ):
                continue
            pair = {item.role, other.role}
            if (
                item.role == other.role and item.role != "individual_device"
            ) or pair in (
                {"house_consumption", "individual_device"},
                {"grid_exchange", "grid_import"},
                {"grid_exchange", "grid_export"},
            ):
                hints.append("overlap")
                break
    return hints


def recommendations(reports: list[EnergySourceReport]) -> list[str]:
    roles = {
        r.role for r in reports if r.status == "ready" and r.unit in UNITS["power"]
    }
    tips = []
    if "house_consumption" not in roles:
        tips.append("house")
    if "grid_exchange" not in roles and not {"grid_import", "grid_export"} <= roles:
        tips.append("grid")
    if not any(
        r.status == "ready"
        and r.unit in UNITS["energy"]
        and r.role in {"grid_import", "house_consumption"}
        for r in reports
    ):
        tips.append("meter")
    if "pv_generation" not in roles:
        tips.append("pv")
    return tips


def boundaries(now: datetime) -> tuple[int, int, int]:
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0, fold=0)
    return tuple(int((midnight - timedelta(days=n)).timestamp()) for n in (2, 1, 0))


def compare_days(rows: Iterable[dict], bounds: tuple[int, int, int]) -> dict | None:
    """HA sum is cumulative at the end of each bucket, including meter resets."""
    start, middle, end = bounds
    sums = {}
    for row in rows:
        number = row.get("sum")
        stamp = row.get("end")
        if (
            type(number) not in (int, float)
            or not math.isfinite(number)
            or stamp in sums
        ):
            return None
        sums[stamp] = number
    if set(sums) != set(range(start, end + 1, 300)) or middle not in sums:
        return None
    before = sums[middle] - sums[start]
    yesterday = sums[end] - sums[middle]
    if not all(math.isfinite(x) for x in (before, yesterday, yesterday - before)):
        return None
    return {"before": before, "yesterday": yesterday, "difference": yesterday - before}
