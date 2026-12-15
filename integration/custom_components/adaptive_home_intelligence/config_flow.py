import base64
import secrets
import uuid
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_ACCESS_KEY,
    CONF_CERTIFICATE_FINGERPRINT,
    CONF_INSTALLATION_ID,
    CONF_PAIRING_CODE,
    CONF_URL,
    DOMAIN,
)
from .url_validation import validate_https_url


def normalize_fingerprint(value: str) -> str:
    normalized = value.strip().lower().replace(":", "")
    if len(normalized) != 64:
        raise ValueError("Certificate fingerprint must contain 32 bytes")
    bytes.fromhex(normalized)
    return normalized


class AHIConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(
        entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        from .options_flow import AHIOptionsFlow

        return AHIOptionsFlow(entry)

    def __init__(self) -> None:
        self.discovery_url: str | None = None
        self.discovery_fingerprint: str | None = None

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> FlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            entry = self.hass.config_entries.async_get_entry(
                self.context["entry_id"]
            )
            if entry is None:
                return self.async_abort(reason="unknown")
            fingerprint = normalize_fingerprint(
                str(user_input[CONF_CERTIFICATE_FINGERPRINT])
            )
            url = validate_https_url(str(entry.data[CONF_URL]))
            installation_id = str(entry.data[CONF_INSTALLATION_ID])
            old_access_key = str(entry.data[CONF_ACCESS_KEY])
            access_key = secrets.token_bytes(32)
            access_key_text = base64.b64encode(access_key).decode("ascii")
            fingerprint_bytes = bytes.fromhex(fingerprint)
            session = async_get_clientsession(self.hass)
            timeout = aiohttp.ClientTimeout(total=10)
            async with session.post(
                f"{url}/pairing/rotate",
                json={
                    "pairing_code": str(user_input[CONF_PAIRING_CODE]),
                    "access_key": access_key_text,
                },
                headers={
                    "X-AHI-Installation-ID": installation_id,
                    "X-AHI-Access-Key": old_access_key,
                },
                timeout=timeout,
                ssl=aiohttp.Fingerprint(fingerprint_bytes),
                allow_redirects=False,
            ) as response:
                if response.status != 202:
                    return self.async_show_form(
                        step_id="reauth_confirm",
                        errors={"base": "cannot_connect"},
                        data_schema=vol.Schema(
                            {
                                vol.Required(CONF_CERTIFICATE_FINGERPRINT): str,
                                vol.Required(CONF_PAIRING_CODE): str,
                            }
                        ),
                    )
            data = dict(entry.data)
            data[CONF_CERTIFICATE_FINGERPRINT] = fingerprint
            data[CONF_ACCESS_KEY] = access_key_text
            self.hass.config_entries.async_update_entry(entry, data=data)
            await self.hass.config_entries.async_reload(entry.entry_id)
            return self.async_abort(reason="reauth_successful")
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CERTIFICATE_FINGERPRINT): str,
                    vol.Required(CONF_PAIRING_CODE): str,
                }
            ),
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                return await self._validate_and_create(user_input)
            except ValueError:
                errors["base"] = "invalid_fingerprint"
            except aiohttp.ClientError:
                errors["base"] = "cannot_connect"
            except TimeoutError:
                errors["base"] = "cannot_connect"

        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default="https://localhost:8443"): str,
                vol.Required(CONF_CERTIFICATE_FINGERPRINT): str,
                vol.Required(CONF_PAIRING_CODE): str,
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    async def async_step_zeroconf(
        self, discovery_info: Any
    ) -> FlowResult:
        host = getattr(discovery_info, "host", None)
        port = getattr(discovery_info, "port", 8443)
        if not isinstance(host, str):
            return self.async_abort(reason="invalid_discovery")
        url = validate_https_url(f"https://{host}:{port}")
        await self.async_set_unique_id(f"ahi-{host}-{port}")
        self._abort_if_unique_id_configured()
        self.discovery_url = url
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            data = {
                CONF_URL: self.discovery_url,
                CONF_CERTIFICATE_FINGERPRINT: user_input[
                    CONF_CERTIFICATE_FINGERPRINT
                ],
                CONF_PAIRING_CODE: user_input[CONF_PAIRING_CODE],
            }
            return await self._validate_and_create(data)
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CERTIFICATE_FINGERPRINT): str,
                    vol.Required(CONF_PAIRING_CODE): str,
                }
            ),
            description_placeholders={"url": self.discovery_url or ""},
        )

    async def _validate_and_create(
        self, user_input: dict[str, Any]
    ) -> FlowResult:
        url = validate_https_url(str(user_input[CONF_URL]))
        fingerprint = normalize_fingerprint(
            str(user_input[CONF_CERTIFICATE_FINGERPRINT])
        )
        pairing_code = str(user_input[CONF_PAIRING_CODE])
        if not pairing_code:
            raise ValueError("Pairing code is required")

        timeout = aiohttp.ClientTimeout(total=10)
        fingerprint_bytes = bytes.fromhex(fingerprint)
        session = async_get_clientsession(self.hass)
        async with session.get(
            f"{url}/health",
            timeout=timeout,
            ssl=aiohttp.Fingerprint(fingerprint_bytes),
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise aiohttp.ClientError("Unexpected health status")
            health = await response.json()
            if not isinstance(health, dict):
                raise aiohttp.ClientError("Invalid health response")
            protocol = health.get("protocol")
            if (
                not isinstance(protocol, dict)
                or protocol.get("major") != 1
                or protocol.get("minor") != 0
            ):
                raise aiohttp.ClientError("Incompatible protocol")
        installation_id = str(uuid.uuid4())
        access_key = secrets.token_bytes(32)
        access_key_text = base64.b64encode(access_key).decode("ascii")
        enrollment_payload = {
            "pairing_code": pairing_code,
            "installation_id": installation_id,
            "access_key": access_key_text,
        }
        async with session.post(
            f"{url}/pairing/enroll",
            json=enrollment_payload,
            timeout=timeout,
            ssl=aiohttp.Fingerprint(fingerprint_bytes),
            allow_redirects=False,
        ) as response:
            if response.status != 202:
                raise aiohttp.ClientError("Pairing was rejected")
            pending = await response.json()
            transaction_id = pending.get("transaction_id") if isinstance(pending, dict) else None
            if not isinstance(transaction_id, str):
                raise aiohttp.ClientError("Invalid pairing transaction")
        confirm_payload = dict(enrollment_payload)
        confirm_payload["transaction_id"] = transaction_id
        async with session.post(
            f"{url}/pairing/enroll",
            json=confirm_payload,
            timeout=timeout,
            ssl=aiohttp.Fingerprint(fingerprint_bytes),
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise aiohttp.ClientError("Pairing confirmation failed")

        await self.async_set_unique_id(installation_id)
        return self.async_create_entry(
            title="AHI Engine",
            data={
                CONF_URL: url,
                CONF_CERTIFICATE_FINGERPRINT: fingerprint,
                CONF_INSTALLATION_ID: installation_id,
                CONF_ACCESS_KEY: access_key_text,
            },
        )
