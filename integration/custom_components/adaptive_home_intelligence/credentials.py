import asyncio
import json
from copy import deepcopy
from pathlib import Path

from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util.file import write_utf8_file_atomic

from .const import (
    CONF_CERTIFICATE_FINGERPRINT,
    CONF_ENGINE_ID,
    CONF_INSTALLATION_ID,
    CONF_URL,
    DOMAIN,
)
from .pairing import PairingClient


class CredentialStore:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.path = Path(hass.config.path(".storage", f"{DOMAIN}.pairings"))
        self.lock = asyncio.Lock()
        self.engine_locks: dict[str, asyncio.Lock] = {}

    def _read(self):
        if not self.path.exists():
            return {"format_version": 1, "engines": {}}
        if self.path.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("Credential journal exceeds size limit")
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError) as error:
            raise ValueError("Invalid credential journal") from error
        if (
            not isinstance(data, dict)
            or data.get("format_version") != 1
            or not isinstance(data.get("engines"), dict)
        ):
            raise ValueError("Invalid credential journal")
        return data

    def _write(self, engine_id, record):
        data = self._read()
        if engine_id not in data["engines"] and len(data["engines"]) >= 128:
            raise ValueError("Too many stored Engines")
        data["engines"][engine_id] = record
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_utf8_file_atomic(
            str(self.path), json.dumps(data, sort_keys=True), private=True
        )

    async def async_load(self, engine_id):
        async with self.lock:
            data = await self.hass.async_add_executor_job(self._read)
            return deepcopy(data["engines"].get(engine_id))

    async def async_save(self, engine_id, record):
        if self.hass.state in (CoreState.stopping, CoreState.final_write):
            raise OSError("Home Assistant is stopping")
        async with self.lock:
            await self.hass.async_add_executor_job(
                self._write, engine_id, deepcopy(record)
            )


def get_pairing_client(hass: HomeAssistant, data) -> PairingClient:
    store = hass.data.get(f"{DOMAIN}_credentials")
    if store is None:
        store = hass.data[f"{DOMAIN}_credentials"] = CredentialStore(hass)
    engine_id = data[CONF_ENGINE_ID]

    async def load():
        return await store.async_load(engine_id)

    async def save(record):
        await store.async_save(engine_id, record)

    return PairingClient(
        async_get_clientsession(hass),
        data[CONF_URL],
        data[CONF_CERTIFICATE_FINGERPRINT],
        engine_id,
        load,
        save,
        store.engine_locks.setdefault(engine_id, asyncio.Lock()),
        data.get(CONF_INSTALLATION_ID),
    )


async def async_import_legacy(hass, data):
    from .const import CONF_ACCESS_KEY, CONF_INSTALLATION_ID

    client = get_pairing_client(hass, data)
    async with client.lock:
        if await client.load() is None and CONF_ACCESS_KEY in data:
            await client.save(
                {
                    "engine_id": data[CONF_ENGINE_ID],
                    "pending": None,
                    "removing": False,
                    "state": "committed",
                    "active": {
                        "installation_id": data[CONF_INSTALLATION_ID],
                        "access_key": data[CONF_ACCESS_KEY],
                    },
                }
            )
