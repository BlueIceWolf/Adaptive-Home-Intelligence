from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult

from .const import CONF_CERTIFICATE_FINGERPRINT, CONF_URL
from .config_flow import normalize_fingerprint


class AHIOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, entry: config_entries.ConfigEntry) -> None:
        self.entry = entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            fingerprint = normalize_fingerprint(
                str(user_input[CONF_CERTIFICATE_FINGERPRINT])
            )
            data = dict(self.entry.data)
            data[CONF_URL] = str(user_input[CONF_URL]).rstrip("/")
            data[CONF_CERTIFICATE_FINGERPRINT] = fingerprint
            self.hass.config_entries.async_update_entry(self.entry, data=data)
            return self.async_create_entry(title="", data={})

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_URL, default=self.entry.data[CONF_URL]
                ): str,
                vol.Required(
                    CONF_CERTIFICATE_FINGERPRINT,
                    default=self.entry.data[CONF_CERTIFICATE_FINGERPRINT],
                ): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)


async def async_get_options_flow(
    entry: config_entries.ConfigEntry,
) -> AHIOptionsFlow:
    return AHIOptionsFlow(entry)
