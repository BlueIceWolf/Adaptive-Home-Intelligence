from collections.abc import Callable
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.translation import async_get_translations

from .const import CONF_URL, DOMAIN
from .energy import (
    CONF_ENERGY_SOURCES,
    ENERGY_ROLES,
    MAX_CANDIDATES,
    MAX_SELECTED_SOURCES,
    EnergyCandidate,
    discover_candidates,
    energy_candidate,
    inspect_sources,
    load_sources,
    source_matches,
)
from .energy_report import format_energy_report
from .insights import suggest_role
from .url_validation import validate_https_url


class AHIOptionsFlow(config_entries.OptionsFlow):
    def __init__(self) -> None:
        self._candidates: list[EnergyCandidate] | None = None
        self._candidate_count = 0
        self._pending: list[dict[str, str]] = []
        self._role_index = 0

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "connection",
                "energy_consent",
                "energy_report",
                "energy_clear",
            ],
        )

    async def async_step_connection(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors = {}
        if user_input is not None:
            try:
                url = validate_https_url(str(user_input[CONF_URL]))
            except (ValueError, KeyError):
                errors["base"] = "invalid_url"
            else:
                if url != self.config_entry.data[CONF_URL]:
                    data = dict(self.config_entry.data)
                    data[CONF_URL] = url
                    self.hass.config_entries.async_update_entry(
                        self.config_entry, data=data
                    )
                return self.async_create_entry(
                    title="", data=dict(self.config_entry.options)
                )
        return self.async_show_form(
            step_id="connection",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_URL, default=self.config_entry.data[CONF_URL]
                    ): str,
                }
            ),
            errors=errors,
        )

    async def async_step_energy_consent(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors = {}
        if user_input is not None:
            if user_input.get("allow_scan") is True:
                self._discover()
                return await self.async_step_energy_select()
            errors["base"] = "permission_required"
        return self.async_show_form(
            step_id="energy_consent",
            data_schema=vol.Schema({vol.Required("allow_scan", default=False): bool}),
            errors=errors,
        )

    def _discover(self) -> None:
        try:
            approved = load_sources(
                self.config_entry.options.get(CONF_ENERGY_SOURCES, [])
            )
        except ValueError:
            approved = []
        self._candidates, self._candidate_count = discover_candidates(
            self.hass.states.async_all("sensor"),
            (source["entity_id"] for source in approved),
        )

    async def async_step_energy_select(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if self._candidates is None:
            return await self.async_step_energy_consent()
        errors = {}
        if user_input is not None:
            power = user_input.get("power_sensors", [])
            energy = user_input.get("energy_sensors", [])
            if not isinstance(power, list) or not isinstance(energy, list):
                errors["base"] = "invalid_selection"
            else:
                requested = power + energy
                if not requested:
                    errors["base"] = "empty_selection"
                elif len(requested) > MAX_SELECTED_SOURCES:
                    errors["base"] = "too_many_sources"
                elif any(not isinstance(item, str) for item in requested) or len(
                    set(requested)
                ) != len(requested):
                    errors["base"] = "invalid_selection"
                else:
                    candidates = {item.entity_id: item for item in self._candidates}
                    if any(
                        entity_id not in candidates
                        or candidates[entity_id].device_class != kind
                        for kind, selected in (("power", power), ("energy", energy))
                        for entity_id in selected
                    ):
                        errors["base"] = "invalid_selection"
                    else:
                        self._pending = [
                            candidates[entity_id].scope() for entity_id in requested
                        ]
                        self._role_index = 0
                        return await self.async_step_energy_roles()
        fields = {}
        for kind, field in (("power", "power_sensors"), ("energy", "energy_sensors")):
            choices = [
                {"value": item.entity_id, "label": item.label}
                for item in self._candidates
                if item.device_class == kind
            ]
            if choices:
                fields[vol.Optional(field, default=[])] = selector.SelectSelector(
                    {
                        "options": choices,
                        "multiple": True,
                        "custom_value": False,
                        "mode": selector.SelectSelectorMode.DROPDOWN,
                    }
                )
        if not fields:
            errors["base"] = "no_candidates"
        return self.async_show_form(
            step_id="energy_select",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={
                "found": str(self._candidate_count),
                "shown": str(len(self._candidates)),
                "maximum": str(MAX_SELECTED_SOURCES),
                "limit": str(MAX_CANDIDATES),
            },
        )

    async def async_step_energy_roles(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if not self._pending or self._candidates is None:
            return await self.async_step_energy_consent()
        if self._role_index >= len(self._pending):
            return await self.async_step_energy_confirm()
        errors = {}
        if user_input is not None:
            role = user_input.get("role")
            if not isinstance(role, str) or role not in ENERGY_ROLES:
                errors["base"] = "invalid_role"
            else:
                self._pending[self._role_index]["role"] = role
                self._role_index += 1
                return await self.async_step_energy_roles()
        source = self._pending[self._role_index]
        candidate = next(c for c in self._candidates if c.entity_id == source["entity_id"])
        label = await self._async_energy_labels()
        return self.async_show_form(
            step_id="energy_roles",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "role", default="unspecified"
                    ): selector.SelectSelector(
                        {
                            "options": list(ENERGY_ROLES),
                            "translation_key": "energy_role",
                            "mode": selector.SelectSelectorMode.DROPDOWN,
                        }
                    ),
                }
            ),
            errors=errors,
            description_placeholders={
                "source": source["entity_id"],
                "unit": source["unit"],
                "suggestion": label("energy_role", suggest_role(candidate)),
                "current": str(self._role_index + 1),
                "count": str(len(self._pending)),
            },
        )

    async def _async_energy_labels(self) -> Callable[[str, str], str]:
        translations = await async_get_translations(
            self.hass,
            self.hass.config.language,
            "selector",
            {DOMAIN},
        )

        def label(group: str, key: str) -> str:
            return translations.get(
                f"component.{DOMAIN}.selector.{group}.options.{key}", key
            )

        return label

    async def async_step_energy_report(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        label = await self._async_energy_labels()

        errors = {}
        try:
            reports = inspect_sources(
                self.config_entry.options.get(CONF_ENERGY_SOURCES, []),
                self.hass.states.get,
            )
        except ValueError:
            errors["base"] = "invalid_selection"
            reports = []
        if errors:
            return self.async_show_form(
                step_id="energy_report",
                data_schema=vol.Schema({}),
                errors=errors,
                description_placeholders={
                    "report": label("energy_report_field", "invalid_selection")
                },
            )
        return self.async_show_menu(
            step_id="energy_report",
            menu_options=["energy_report", "init"],
            description_placeholders={"report": format_energy_report(reports, label)},
        )

    async def async_step_energy_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if not self._pending or self._candidates is None:
            return await self.async_step_energy_consent()
        errors = {}
        if user_input is not None:
            if user_input.get("allow_observation") is not True:
                errors["base"] = "permission_required"
            else:
                for source in self._pending:
                    state = self.hass.states.get(source["entity_id"])
                    candidate = (
                        energy_candidate(state.entity_id, state.attributes)
                        if state
                        else None
                    )
                    if not source_matches(candidate, source):
                        self._pending = []
                        self._discover()
                        return self.async_show_form(
                            step_id="energy_changed",
                            data_schema=vol.Schema({}),
                        )
                options = dict(self.config_entry.options)
                options[CONF_ENERGY_SOURCES] = self._pending
                return self.async_create_entry(title="", data=options)
        label = await self._async_energy_labels()
        return self.async_show_form(
            step_id="energy_confirm",
            data_schema=vol.Schema(
                {vol.Required("allow_observation", default=False): bool}
            ),
            errors=errors,
            description_placeholders={
                "sources": "; ".join(
                    f"{source['entity_id']} ({label('energy_role', source.get('role', 'unspecified'))})"
                    for source in self._pending
                ),
                "count": str(len(self._pending)),
            },
        )

    async def async_step_energy_changed(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        return await self.async_step_energy_select()

    async def async_step_energy_clear(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors = {}
        if user_input is not None:
            if user_input.get("confirm_clear") is True:
                options = dict(self.config_entry.options)
                options.pop(CONF_ENERGY_SOURCES, None)
                return self.async_create_entry(title="", data=options)
            errors["base"] = "permission_required"
        return self.async_show_form(
            step_id="energy_clear",
            data_schema=vol.Schema(
                {vol.Required("confirm_clear", default=False): bool}
            ),
            errors=errors,
        )
