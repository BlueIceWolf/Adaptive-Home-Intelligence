from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult

from .const import CONF_URL
from .url_validation import validate_https_url


class AHIOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, entry: config_entries.ConfigEntry) -> None:
        self.entry = entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                url = validate_https_url(str(user_input[CONF_URL]))
            except ValueError:
                errors["base"] = "invalid_url"
            else:
                data = dict(self.entry.data)
                data[CONF_URL] = url
                self.hass.config_entries.async_update_entry(self.entry, data=data)
                return self.async_create_entry(title="", data={})

        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=self.entry.data[CONF_URL]): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)


async def async_get_options_flow(
    entry: config_entries.ConfigEntry,
) -> AHIOptionsFlow:
    return AHIOptionsFlow(entry)
