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
    CONF_ENGINE_ID,
    CONF_INSTALLATION_ID,
    CONF_PAIRING_CODE,
    CONF_URL,
    DOMAIN,
)
from .protocol import read_json, validate_identity, validate_protocol
from .url_validation import discovery_https_url, validate_https_url


def normalize_fingerprint(value: str) -> str:
    normalized = value.strip().lower().replace(":", "")
    if len(normalized) != 64:
        raise ValueError("Certificate fingerprint must contain 32 bytes")
    bytes.fromhex(normalized)
    return normalized


class AHIConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 2

    @staticmethod
    def async_get_options_flow(
        entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        from .options_flow import AHIOptionsFlow

        return AHIOptionsFlow(entry)

    def __init__(self) -> None:
        self.discovery_url: str | None = None
        self.discovery_fingerprint: str | None = None
        self.discovery_engine_id: str | None = None

    def _find_configured_entry(
        self, engine_id: str
    ) -> config_entries.ConfigEntry | None:
        unique_id = f"engine:{engine_id}"
        return next(
            (
                entry
                for entry in self._async_current_entries()
                if entry.unique_id == unique_id
                or entry.data.get(CONF_ENGINE_ID) == engine_id
            ),
            None,
        )

    async def _async_refresh_existing_entry(
        self,
        entry: config_entries.ConfigEntry,
        url: str,
        engine_id: str,
    ) -> bool:
        try:
            fingerprint = bytes.fromhex(
                normalize_fingerprint(str(entry.data[CONF_CERTIFICATE_FINGERPRINT]))
            )
            async with async_get_clientsession(self.hass).get(
                f"{url}/protocol",
                headers={
                    "X-AHI-Installation-ID": str(entry.data[CONF_INSTALLATION_ID]),
                    "X-AHI-Access-Key": str(entry.data[CONF_ACCESS_KEY]),
                },
                timeout=aiohttp.ClientTimeout(total=10),
                ssl=aiohttp.Fingerprint(fingerprint),
                allow_redirects=False,
            ) as response:
                if response.status != 200:
                    return False
                protocol = await read_json(response)
                validate_protocol(protocol, engine_id)
        except (aiohttp.ClientError, KeyError, TimeoutError, ValueError):
            return False

        return True

    async def _async_handle_discovery(self, url: str, engine_id: str) -> FlowResult:
        self.discovery_url = url
        self.discovery_engine_id = engine_id
        existing = self._find_configured_entry(engine_id)
        if existing is not None:
            if await self._async_refresh_existing_entry(existing, url, engine_id):
                await self.async_set_unique_id(f"engine:{engine_id}")
                self._abort_if_unique_id_configured(updates={CONF_URL: url})
            return self.async_abort(reason="already_configured")
        return await self.async_step_confirm()

    async def _async_request_pairing_code(
        self,
        session: aiohttp.ClientSession,
        url: str,
        admin_code: str,
        fingerprint: bytes,
        timeout: aiohttp.ClientTimeout,
    ) -> str:
        async with session.post(
            f"{url}/pairing/request",
            json={},
            headers={"X-AHI-Pairing-Code": admin_code},
            timeout=timeout,
            ssl=aiohttp.Fingerprint(fingerprint),
            allow_redirects=False,
        ) as response:
            if response.status != 201:
                raise aiohttp.ClientError("Pairing authorization was rejected")
            data = await read_json(response)
            pairing_code = data.get("pairing_code") if isinstance(data, dict) else None
            if not isinstance(pairing_code, str) or len(pairing_code) != 32:
                raise aiohttp.ClientError("Invalid pairing authorization response")
            return pairing_code

    async def async_step_hassio(self, discovery_info: Any) -> FlowResult:
        config = getattr(discovery_info, "config", {})
        host = config.get("host") if isinstance(config, dict) else None
        port = config.get("port", 8443) if isinstance(config, dict) else 8443
        engine_id = config.get("engine_id") if isinstance(config, dict) else None
        if (
            not isinstance(host, str)
            or not host
            or not isinstance(port, int)
            or isinstance(port, bool)
            or not 1 <= port <= 65535
            or not isinstance(engine_id, str)
            or not engine_id
            or len(engine_id) > 128
        ):
            return self.async_abort(reason="invalid_discovery")
        try:
            url = discovery_https_url(host, port)
        except ValueError:
            return self.async_abort(reason="invalid_discovery")
        self.discovery_fingerprint = None
        return await self._async_handle_discovery(url, engine_id)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> FlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                entry = self.hass.config_entries.async_get_entry(
                    self.context["entry_id"]
                )
                if entry is None:
                    return self.async_abort(reason="unknown")
                url = validate_https_url(str(entry.data[CONF_URL]))
                fingerprint = normalize_fingerprint(
                    str(user_input[CONF_CERTIFICATE_FINGERPRINT])
                )
                await self._async_check_health(
                    url, fingerprint, str(entry.data[CONF_ENGINE_ID])
                )
                installation_id = str(entry.data[CONF_INSTALLATION_ID])
                access_key = await self._async_enroll(
                    url,
                    fingerprint,
                    str(user_input[CONF_PAIRING_CODE]),
                    installation_id,
                    str(entry.data[CONF_ENGINE_ID]),
                    recovery=True,
                )
                data = dict(entry.data)
                data[CONF_CERTIFICATE_FINGERPRINT] = fingerprint
                data[CONF_ACCESS_KEY] = access_key
                self.hass.config_entries.async_update_entry(entry, data=data)
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
            except ValueError:
                errors["base"] = "invalid_fingerprint"
            except (aiohttp.ClientError, TimeoutError):
                errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="reauth_confirm",
            errors=errors,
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
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_zeroconf(self, discovery_info: Any) -> FlowResult:
        host = getattr(discovery_info, "host", None)
        port = getattr(discovery_info, "port", 8443)
        properties = getattr(discovery_info, "properties", {}) or {}
        engine_id = None
        if isinstance(properties, dict):
            engine_id = properties.get("engine_id")
            if engine_id is None:
                engine_id = properties.get(b"engine_id")
        if not isinstance(host, str):
            return self.async_abort(reason="invalid_discovery")
        if isinstance(engine_id, bytes):
            try:
                engine_id = engine_id.decode("utf-8")
            except UnicodeDecodeError:
                return self.async_abort(reason="invalid_discovery")
        if not isinstance(engine_id, str) or not engine_id or len(engine_id) > 128:
            return self.async_abort(reason="invalid_discovery")
        if (
            not isinstance(port, int)
            or isinstance(port, bool)
            or not 1 <= port <= 65535
        ):
            return self.async_abort(reason="invalid_discovery")
        try:
            url = discovery_https_url(host, port)
        except ValueError:
            return self.async_abort(reason="invalid_discovery")
        self.discovery_fingerprint = None
        return await self._async_handle_discovery(url, engine_id)

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_URL: self.discovery_url,
                CONF_CERTIFICATE_FINGERPRINT: user_input[CONF_CERTIFICATE_FINGERPRINT],
                CONF_PAIRING_CODE: user_input[CONF_PAIRING_CODE],
            }
            try:
                return await self._validate_and_create(data)
            except ValueError:
                errors["base"] = "invalid_fingerprint"
            except (aiohttp.ClientError, TimeoutError):
                errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="confirm",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CERTIFICATE_FINGERPRINT): str,
                    vol.Required(CONF_PAIRING_CODE): str,
                }
            ),
            description_placeholders={"url": self.discovery_url or ""},
        )

    async def _validate_and_create(self, user_input: dict[str, Any]) -> FlowResult:
        url = validate_https_url(str(user_input[CONF_URL]))
        fingerprint = normalize_fingerprint(
            str(user_input[CONF_CERTIFICATE_FINGERPRINT])
        )
        pairing_code = str(user_input[CONF_PAIRING_CODE])
        if not pairing_code:
            raise ValueError("Administrator authorization code is required")

        engine_id = await self._async_check_health(
            url, fingerprint, self.discovery_engine_id
        )
        await self.async_set_unique_id(f"engine:{engine_id}")
        existing = self._find_configured_entry(engine_id)
        if existing is not None:
            if await self._async_refresh_existing_entry(existing, url, engine_id):
                self._abort_if_unique_id_configured(updates={CONF_URL: url})
            return self.async_abort(reason="already_configured")
        self._abort_if_unique_id_configured()
        installation_id = str(uuid.uuid4())
        access_key_text = await self._async_enroll(
            url,
            fingerprint,
            pairing_code,
            installation_id,
            engine_id,
        )
        return self.async_create_entry(
            title="AHI Engine",
            data={
                CONF_URL: url,
                CONF_CERTIFICATE_FINGERPRINT: fingerprint,
                CONF_INSTALLATION_ID: installation_id,
                CONF_ACCESS_KEY: access_key_text,
                CONF_ENGINE_ID: engine_id,
            },
        )

    async def _async_check_health(
        self,
        url: str,
        fingerprint: str,
        expected_id: str | None,
    ) -> str:
        async with async_get_clientsession(self.hass).get(
            f"{url}/health",
            timeout=aiohttp.ClientTimeout(total=10),
            ssl=aiohttp.Fingerprint(bytes.fromhex(fingerprint)),
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise aiohttp.ClientError("Unexpected health status")
            health = await read_json(response)
        engine_id = validate_identity(health, expected_id)
        if (
            set(health) != {"status", "engine_id", "engine_version", "protocol"}
            or health["status"] != "ok"
        ):
            raise aiohttp.ClientError("Invalid health response")
        return engine_id

    async def _async_enroll(
        self,
        url: str,
        fingerprint: str,
        pairing_code: str,
        installation_id: str,
        engine_id: str,
        *,
        recovery: bool = False,
    ) -> str:
        timeout = aiohttp.ClientTimeout(total=10)
        fingerprint_bytes = bytes.fromhex(fingerprint)
        session = async_get_clientsession(self.hass)
        endpoint = "/pairing/recover" if recovery else "/pairing/enroll"
        pairing_code = await self._async_request_pairing_code(
            session,
            url,
            pairing_code,
            fingerprint_bytes,
            timeout,
        )
        access_key = secrets.token_bytes(32)
        access_key_text = base64.b64encode(access_key).decode("ascii")
        enrollment_payload = {
            "pairing_code": pairing_code,
            "installation_id": installation_id,
            "access_key": access_key_text,
        }
        async with session.post(
            f"{url}{endpoint}",
            json=enrollment_payload,
            timeout=timeout,
            ssl=aiohttp.Fingerprint(fingerprint_bytes),
            allow_redirects=False,
        ) as response:
            if response.status != 202:
                raise aiohttp.ClientError("Pairing was rejected")
            pending = await read_json(response)
            transaction_id = (
                pending.get("transaction_id") if isinstance(pending, dict) else None
            )
            if not isinstance(transaction_id, str):
                raise aiohttp.ClientError("Invalid pairing transaction")
        confirm_payload = dict(enrollment_payload)
        confirm_payload["transaction_id"] = transaction_id
        async with session.post(
            f"{url}{endpoint}",
            json=confirm_payload,
            timeout=timeout,
            ssl=aiohttp.Fingerprint(fingerprint_bytes),
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise aiohttp.ClientError("Pairing confirmation failed")
            async with session.get(
                f"{url}/protocol",
                headers={
                    "X-AHI-Installation-ID": installation_id,
                    "X-AHI-Access-Key": access_key_text,
                },
                timeout=timeout,
                ssl=aiohttp.Fingerprint(fingerprint_bytes),
                allow_redirects=False,
            ) as verified:
                if verified.status != 200:
                    raise aiohttp.ClientError("Authentication verification failed")
                protocol = await read_json(verified)
                validate_protocol(protocol, engine_id)
        return access_key_text
