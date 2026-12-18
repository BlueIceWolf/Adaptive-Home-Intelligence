from collections.abc import Callable, Iterable
from html import escape

from .energy import EnergySourceReport


def _code(value: str) -> str:
    text = " ".join(value.split()).replace("`", "'")
    return f"`{escape(text)}`"


def format_energy_report(
    reports: Iterable[EnergySourceReport], label: Callable[[str, str], str]
) -> str:
    sections = []
    for report in reports:
        advice = (
            "assign_role"
            if report.status == "ready" and report.role == "unspecified"
            else report.status
        )
        missing = label("energy_report_field", "not_available")
        fields = [
            ("role", label("energy_role", report.role)),
            ("value", report.value if report.value is not None else missing),
            ("unit", report.unit),
            ("last_reported", report.last_reported or missing),
            ("status", label("energy_status", report.status)),
        ]
        if report.reported_unit is not None and report.reported_unit != report.unit:
            fields.append(("reported_unit", report.reported_unit))
        lines = [f"### {_code(report.entity_id)}"]
        lines.extend(
            f"- {label('energy_report_field', key)}: {_code(value)}"
            for key, value in fields
        )
        lines.append(
            f"- {label('energy_report_field', 'next_step')}: {label('energy_advice', advice)}"
        )
        sections.append("\n".join(lines))
    return (
        "\n\n".join(sections)
        if sections
        else label("energy_report_field", "no_sources")
    )
