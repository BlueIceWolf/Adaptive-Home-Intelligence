import asyncio
import base64
import re
import secrets
import uuid
from collections.abc import Awaitable, Callable
from copy import deepcopy
from typing import Any

import aiohttp

from .protocol import read_json, validate_identity, validate_protocol
from .url_validation import validate_https_url


class PairingError(Exception):
    def __init__(self, code: str, status: int | None = None):
        super().__init__(code)
        self.status = status


class PairingClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        url: str,
        fingerprint: str,
        engine_id: str,
        load: Callable[[], Awaitable[dict[str, Any] | None]],
        save: Callable[[dict[str, Any]], Awaitable[None]],
        lock: asyncio.Lock,
        installation_id: str | None = None,
    ) -> None:
        self.installation_id = installation_id
        self.session = session
        self.url = validate_https_url(url)
        if not isinstance(fingerprint, str) or not re.fullmatch(
            r"[a-fA-F0-9]{64}", fingerprint
        ):
            raise ValueError("Invalid SHA-256 certificate fingerprint")
        self.fingerprint = fingerprint
        self.engine_id = engine_id
        self.load = load
        self.save = save
        self.lock = lock
        self.last_protocol = None

    async def _load_record(self):
        record = deepcopy(await self.load())
        if record is None:
            return None
        if (
            not isinstance(record, dict)
            or record.get("engine_id") != self.engine_id
            or not isinstance(record.get("removing", False), bool)
        ):
            raise PairingError("storage_error")
        for name in ("active", "pending"):
            item = record.get(name)
            if item is None:
                continue
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("installation_id"), str)
                or not 1 <= len(item["installation_id"]) <= 128
            ):
                raise PairingError("storage_error")
            try:
                key = base64.b64decode(item["access_key"], validate=True)
            except (KeyError, ValueError, TypeError) as error:
                raise PairingError("storage_error") from error
            if len(key) != 32:
                raise PairingError("storage_error")
            if name == "pending" and (
                not isinstance(item.get("transaction_id"), str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", item["transaction_id"])
                or not isinstance(item.get("mode"), str)
                or item["mode"] not in {"enroll", "recover", "rotate"}
                or not isinstance(item.get("state"), str)
                or item["state"] not in {"local_prepared", "commit_requested"}
            ):
                raise PairingError("storage_error")
        return record

    async def _request(self, method: str, path: str, *, payload=None, headers=None):
        async with self.session.request(
            method,
            self.url + path,
            json=payload,
            headers=headers,
            ssl=aiohttp.Fingerprint(bytes.fromhex(self.fingerprint)),
            timeout=aiohttp.ClientTimeout(total=10),
            allow_redirects=False,
        ) as response:
            data = await read_json(response)
            if response.status >= 300 and response.status != 404:
                raise PairingError(
                    "authorization_required"
                    if response.status in {401, 403, 409}
                    else "cannot_connect",
                    response.status,
                )
            return response.status, data

    @staticmethod
    def _headers(active):
        return {
            "X-AHI-Installation-ID": active["installation_id"],
            "X-AHI-Access-Key": active["access_key"],
        }

    async def async_protocol(self, active):
        status, data = await self._request(
            "GET", "/protocol", headers=self._headers(active)
        )
        if status != 200:
            raise PairingError("cannot_connect")
        validate_protocol(data, self.engine_id)
        self.last_protocol = data
        return data

    async def _verify_identity(self):
        status, data = await self._request("GET", "/health")
        if status != 200 or data.get("status") != "ok":
            raise PairingError("cannot_connect")
        validate_identity(data, self.engine_id)

    async def _transaction(self, pending, operation, admin_code=None, active=None):
        payload = {
            key: pending[key]
            for key in ("transaction_id", "installation_id", "access_key", "mode")
        }
        payload["operation"] = operation
        headers = {} if active is None else self._headers(active)
        if admin_code:
            headers["X-AHI-Pairing-Code"] = admin_code
        return await self._request(
            "POST", "/pairing/transaction", payload=payload, headers=headers
        )

    async def async_pair(
        self, admin_code: str | None = None, *, recovery=False, rotate=False
    ):
        async with self.lock:
            record = await self._load_record() or {
                "engine_id": self.engine_id,
                "active": None,
                "pending": None,
                "removing": False,
            }
            if record.get("removing"):
                await self._remove(record)
                record = {
                    "engine_id": self.engine_id,
                    "active": None,
                    "pending": None,
                    "removing": False,
                }
            active = record.get("active")
            if active and not record.get("pending") and not recovery and not rotate:
                await self.async_protocol(active)
                return active
            await self._verify_identity()
            if not record.get("pending"):
                if not admin_code:
                    raise PairingError("authorization_required")
                record["state"] = "preparing"
                record["pending"] = {
                    "transaction_id": secrets.token_urlsafe(32),
                    "installation_id": active["installation_id"]
                    if active
                    else self.installation_id or str(uuid.uuid4()),
                    "access_key": base64.b64encode(secrets.token_bytes(32)).decode(
                        "ascii"
                    ),
                    "mode": "rotate" if rotate else "recover" if recovery else "enroll",
                    "state": "local_prepared",
                }
                await self.save(record)
            pending = record["pending"]
            status, state = await self._transaction(pending, "status")
            if status == 404 or state.get("state") in {"expired", "cancelled"}:
                if not admin_code:
                    raise PairingError("authorization_required")
                if recovery:
                    pending["mode"] = "recover"
                    pending["transaction_id"] = secrets.token_urlsafe(32)
                    await self.save(record)
                if status != 404:
                    pending["transaction_id"] = secrets.token_urlsafe(32)
                    pending["state"] = "local_prepared"
                    await self.save(record)
                status, state = await self._transaction(
                    pending, "prepare", admin_code, active
                )
                if status == 404:
                    raise PairingError("engine_upgrade_required")
            if state.get("state") == "prepared":
                pending["state"] = "commit_requested"
                await self.save(record)
                status, state = await self._transaction(pending, "commit")
            if state.get("state") != "committed":
                raise PairingError("authorization_required")
            candidate = {key: pending[key] for key in ("installation_id", "access_key")}
            await self.async_protocol(candidate)
            record["active"] = candidate
            record["pending"] = None
            record["state"] = "committed"
            await self.save(record)
            return candidate

    async def async_remove(self):
        async with self.lock:
            record = await self._load_record()
            if not record:
                if self.installation_id:
                    raise PairingError("authorization_required")
                return
            record["removing"] = True
            record["state"] = "removing"
            await self.save(record)
            await self._remove(record)

    async def _revoke_key(self, active):
        try:
            status, _ = await self._request(
                "POST", "/pairing/revoke", payload={}, headers=self._headers(active)
            )
        except PairingError as error:
            if error.status != 401:
                raise
            try:
                await self.async_protocol(active)
            except PairingError as verification:
                if verification.status == 401:
                    return
                raise
            raise PairingError("cannot_connect") from error
        if status != 200:
            raise PairingError("engine_upgrade_required")

    async def _remove(self, record):
        await self._verify_identity()
        pending = record.get("pending")
        if pending:
            status, state = await self._transaction(pending, "status")
            if status == 200 and state.get("state") == "prepared":
                await self._transaction(pending, "cancel")
            await self._revoke_key(pending)
        active = record.get("active")
        if active and (not pending or active["access_key"] != pending["access_key"]):
            await self._revoke_key(active)
        await self.save(
            {
                "engine_id": self.engine_id,
                "active": None,
                "pending": None,
                "removing": False,
                "state": "removed",
            }
        )
