import asyncio
import base64
import secrets
import uuid
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig

from .const import (
    CONF_ACCESS_KEY,
    CONF_CERTIFICATE_FINGERPRINT,
    CONF_INSTALLATION_ID,
    CONF_PAIRING_CODE,
    CONF_URL,
    CORE_VERSION,
    DOMAIN,
    PROTOCOL_VERSION,
)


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
            except asyncio.TimeoutError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"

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
        url = f"https://{host}:{port}"
        await self.async_set_unique_id(f"ahi-{host}-{port}")
        self._abort_if_unique_id_configured()
        self.discovery_url = url
        return await self.async_step_user()

    async def _validate_and_create(
        self, user_input: dict[str, Any]
    ) -> FlowResult:
        url = str(user_input[CONF_URL]).rstrip("/")
        fingerprint = normalize_fingerprint(
            str(user_input[CONF_CERTIFICATE_FINGERPRINT])
        )
        pairing_code = str(user_input[CONF_PAIRING_CODE])
        if not pairing_code:
            raise ValueError("Pairing code is required")

        timeout = aiohttp.ClientTimeout(total=10)
        fingerprint_bytes = bytes.fromhex(fingerprint)
        connector = aiohttp.TCPConnector(
            ssl=aiohttp.Fingerprint(fingerprint_bytes)
        )
        async with aiohttp.ClientSession(
            timeout=timeout, connector=connector
        ) as session:
            async with session.get(f"{url}/health") as response:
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
        async with aiohttp.ClientSession(
            timeout=timeout,
            connector=aiohttp.TCPConnector(
                ssl=aiohttp.Fingerprint(fingerprint_bytes)
            ),
        ) as session:
            async with session.post(
                f"{url}/pairing/enroll",
                json={
                    "pairing_code": pairing_code,
                    "installation_id": installation_id,
                    "access_key": access_key_text,
                },
            ) as response:
                if response.status != 200:
                    raise aiohttp.ClientError("Pairing was rejected")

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
