import hashlib
import json
import os
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from engine.storage import JsonStore

PAIRING_TTL_SECONDS = 300


def generate_pairing_code() -> str:
    return secrets.token_hex(16)


def generate_access_key() -> bytes:
    return secrets.token_bytes(32)


def digest(value: bytes | str) -> str:
    if isinstance(value, str):
        value = value.encode("ascii")
    return hashlib.sha256(value).hexdigest()


@dataclass(frozen=True)
class PairingSecret:
    secret_hash: str
    expires_at: float


@dataclass(frozen=True)
class Credential:
    installation_id: str
    key_hash: str
    protocol_major: int
    revoked: bool = False
    key_hash_previous: str | None = None


class PairingStore:
    def __init__(self, storage_path: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._pairings: dict[str, PairingSecret] = {}
        self._credentials: dict[str, Credential] = {}
        self._pending: dict[str, tuple[str, str, str, float]] = {}
        self._recovery_pending: set[str] = set()
        self._rotation_pending: dict[str, tuple[str, str, str, float]] = {}
        self._rotation_completed: dict[str, tuple[str, str, float]] = {}
        self._storage_path = storage_path
        if storage_path is not None:
            storage_path.parent.mkdir(parents=True, exist_ok=True)
            self._load()

    def _load(self) -> None:
        if self._storage_path is None or not self._storage_path.exists():
            return
        os.chmod(self._storage_path, 0o600)
        with self._storage_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict) or data.get("format_version") not in (1, 2):
            raise ValueError("Unsupported pairing storage format")
        credentials = data.get("credentials")
        if not isinstance(credentials, dict):
            raise TypeError("Invalid pairing storage")
        for installation_id, key_hash in credentials.items():
            if isinstance(key_hash, str) and isinstance(installation_id, str):
                self._credentials[installation_id] = Credential(
                    installation_id=installation_id,
                    key_hash=key_hash,
                    protocol_major=1,
                    revoked=False,
                )
        if data.get("format_version") == 2:
            pending = data.get("pending")
            if isinstance(pending, dict):
                for transaction_id, item in pending.items():
                    if not isinstance(item, dict):
                        continue
                    code_hash = item.get("code_hash")
                    installation_id = item.get("installation_id")
                    key_hash = item.get("key_hash")
                    expires_at = item.get("expires_at")
                    if (
                        isinstance(transaction_id, str)
                        and isinstance(code_hash, str)
                        and isinstance(installation_id, str)
                        and isinstance(key_hash, str)
                        and isinstance(expires_at, (int, float))
                    ):
                        self._pending[transaction_id] = (
                            code_hash,
                            installation_id,
                            key_hash,
                            float(expires_at),
                        )
                        if item.get("replace_existing") is True:
                            self._recovery_pending.add(transaction_id)
            rotations = data.get("rotation_pending")
            if isinstance(rotations, dict):
                for transaction_id, item in rotations.items():
                    if not isinstance(item, dict):
                        continue
                    installation_id = item.get("installation_id")
                    old_key_hash = item.get("old_key_hash")
                    new_key_hash = item.get("new_key_hash")
                    expires_at = item.get("expires_at")
                    if (
                        isinstance(transaction_id, str)
                        and isinstance(installation_id, str)
                        and isinstance(old_key_hash, str)
                        and isinstance(new_key_hash, str)
                        and isinstance(expires_at, (int, float))
                    ):
                        self._rotation_pending[transaction_id] = (
                            installation_id,
                            old_key_hash,
                            new_key_hash,
                            float(expires_at),
                        )
            completed = data.get("rotation_completed")
            if isinstance(completed, dict):
                for transaction_id, item in completed.items():
                    if not isinstance(item, dict):
                        continue
                    installation_id = item.get("installation_id")
                    new_key_hash = item.get("new_key_hash")
                    expires_at = item.get("expires_at")
                    if (
                        isinstance(transaction_id, str)
                        and isinstance(installation_id, str)
                        and isinstance(new_key_hash, str)
                        and isinstance(expires_at, (int, float))
                    ):
                        self._rotation_completed[transaction_id] = (
                            installation_id,
                            new_key_hash,
                            float(expires_at),
                        )

    def _persist(self) -> None:
        if self._storage_path is None:
            return
        data = {
            "format_version": 2,
            "credentials": {
                installation_id: credential.key_hash
                for installation_id, credential in self._credentials.items()
                if not credential.revoked
            },
            "pending": {
                transaction_id: {
                    "code_hash": code_hash,
                    "installation_id": installation_id,
                    "key_hash": key_hash,
                    "expires_at": expires_at,
                    "replace_existing": transaction_id in self._recovery_pending,
                }
                for transaction_id, (
                    code_hash,
                    installation_id,
                    key_hash,
                    expires_at,
                ) in self._pending.items()
            },
            "rotation_pending": {
                transaction_id: {
                    "installation_id": installation_id,
                    "old_key_hash": old_key_hash,
                    "new_key_hash": new_key_hash,
                    "expires_at": expires_at,
                }
                for transaction_id, (
                    installation_id,
                    old_key_hash,
                    new_key_hash,
                    expires_at,
                ) in self._rotation_pending.items()
            },
            "rotation_completed": {
                transaction_id: {
                    "installation_id": installation_id,
                    "new_key_hash": new_key_hash,
                    "expires_at": expires_at,
                }
                for transaction_id, (
                    installation_id,
                    new_key_hash,
                    expires_at,
                ) in self._rotation_completed.items()
            },
        }
        JsonStore(self._storage_path).write(data)

    def create_pairing(self, code: str | None = None) -> tuple[str, float]:
        code = code or generate_pairing_code()
        expires_at = time.time() + PAIRING_TTL_SECONDS
        with self._lock:
            self.remove_expired_pairings_locked(time.time())
            if (
                len(self._pairings) + len(self._pending) + len(self._rotation_pending)
                >= 8
            ):
                raise RuntimeError("Too many open pairing requests")
            self._pairings[digest(code)] = PairingSecret(digest(code), expires_at)
        return code, expires_at

    def remove_expired_pairings_locked(self, now: float) -> int:
        expired = [
            code_hash
            for code_hash, pairing in self._pairings.items()
            if now >= pairing.expires_at
        ]
        for code_hash in expired:
            del self._pairings[code_hash]
        pending_expired = [
            transaction_id
            for transaction_id, (_, _, _, expires_at) in self._pending.items()
            if now >= expires_at
        ]
        for transaction_id in pending_expired:
            del self._pending[transaction_id]
            self._recovery_pending.discard(transaction_id)
        rotation_expired = [
            transaction_id
            for transaction_id, (_, _, _, expires_at) in self._rotation_pending.items()
            if now >= expires_at
        ]
        for transaction_id in rotation_expired:
            del self._rotation_pending[transaction_id]
        completed_expired = [
            transaction_id
            for transaction_id, (_, _, expires_at) in self._rotation_completed.items()
            if now >= expires_at
        ]
        for transaction_id in completed_expired:
            del self._rotation_completed[transaction_id]
        return (
            len(expired)
            + len(pending_expired)
            + len(rotation_expired)
            + len(completed_expired)
        )

    def prepare_enrollment(
        self,
        code: str,
        installation_id: str,
        access_key: bytes,
        *,
        replace_existing: bool = False,
    ) -> str | None:
        code_hash = digest(code)
        with self._lock:
            now = time.time()
            self.remove_expired_pairings_locked(now)
            pairing = self._pairings.get(code_hash)
            if pairing is None or now >= pairing.expires_at:
                return None
            if installation_id in self._credentials and not replace_existing:
                return None
            transaction_id = secrets.token_urlsafe(32)
            self._pending[transaction_id] = (
                code_hash,
                installation_id,
                digest(access_key),
                now + 300,
            )
            if replace_existing:
                self._recovery_pending.add(transaction_id)
            del self._pairings[code_hash]
            try:
                self._persist()
            except Exception:
                del self._pending[transaction_id]
                self._recovery_pending.discard(transaction_id)
                self._pairings[code_hash] = pairing
                raise
            return transaction_id

    def store_pending_key(self, transaction_id: str, access_key: bytes) -> bool:
        with self._lock:
            now = time.time()
            self.remove_expired_pairings_locked(now)
            pending = self._pending.get(transaction_id)
            if pending is None:
                return False
            _code_hash, installation_id, key_hash_pending, expires_at = pending
            replacing = transaction_id in self._recovery_pending
            if now >= expires_at or (
                installation_id in self._credentials and not replacing
            ):
                del self._pending[transaction_id]
                self._recovery_pending.discard(transaction_id)
                return False
            if not secrets.compare_digest(key_hash_pending, digest(access_key)):
                del self._pending[transaction_id]
                self._recovery_pending.discard(transaction_id)
                return False
            key_hash = digest(access_key)
            previous = self._credentials.get(installation_id)
            credential = Credential(
                installation_id=installation_id,
                key_hash=key_hash,
                protocol_major=1,
            )
            del self._pending[transaction_id]
            self._credentials[installation_id] = credential
            try:
                self._persist()
            except Exception:
                if previous is None:
                    del self._credentials[installation_id]
                else:
                    self._credentials[installation_id] = previous
                self._pending[transaction_id] = pending
                raise
            self._recovery_pending.discard(transaction_id)
            return True

    def rotate_key(self, installation_id: str, access_key: bytes) -> bool:
        with self._lock:
            credential = self._credentials.get(installation_id)
            if credential is None or credential.revoked:
                return False
            old_hash = credential.key_hash
            rotated = Credential(
                installation_id=installation_id,
                key_hash=digest(access_key),
                protocol_major=credential.protocol_major,
                key_hash_previous=old_hash,
            )
            self._credentials[installation_id] = rotated
            try:
                self._persist()
            except Exception:
                self._credentials[installation_id] = credential
                raise
            return True

    def rotate_key_with_pairing(
        self,
        code: str,
        installation_id: str,
        old_access_key: bytes,
        new_access_key: bytes,
    ) -> str | None:
        code_hash = digest(code)
        with self._lock:
            now = time.time()
            self.remove_expired_pairings_locked(now)
            pairing = self._pairings.get(code_hash)
            if pairing is None or now >= pairing.expires_at:
                return None
            credential = self._credentials.get(installation_id)
            if credential is None or credential.revoked:
                return None
            if not secrets.compare_digest(credential.key_hash, digest(old_access_key)):
                return None
            del self._pairings[code_hash]
            transaction_id = secrets.token_urlsafe(32)
            self._rotation_pending[transaction_id] = (
                installation_id,
                digest(old_access_key),
                digest(new_access_key),
                now + 300,
            )
            try:
                self._persist()
            except Exception:
                del self._rotation_pending[transaction_id]
                self._pairings[code_hash] = pairing
                raise
            return transaction_id

    def confirm_rotation(
        self,
        transaction_id: str,
        installation_id: str,
        old_access_key: bytes,
        new_access_key: bytes,
    ) -> bool:
        with self._lock:
            now = time.time()
            self.remove_expired_pairings_locked(now)
            completed = self._rotation_completed.get(transaction_id)
            if completed is not None:
                completed_installation, completed_new_hash, expires_at = completed
                return (
                    now < expires_at
                    and completed_installation == installation_id
                    and secrets.compare_digest(
                        completed_new_hash, digest(new_access_key)
                    )
                )
            pending = self._rotation_pending.get(transaction_id)
            if pending is None:
                return False
            pending_installation, old_hash, new_hash, expires_at = pending
            if (
                now >= expires_at
                or pending_installation != installation_id
                or not secrets.compare_digest(old_hash, digest(old_access_key))
                or not secrets.compare_digest(new_hash, digest(new_access_key))
            ):
                return False
            credential = self._credentials.get(installation_id)
            if credential is None or credential.revoked:
                return False
            if not secrets.compare_digest(credential.key_hash, old_hash):
                return False
            rotated = Credential(
                installation_id=installation_id,
                key_hash=new_hash,
                protocol_major=1,
                key_hash_previous=old_hash,
            )
            del self._rotation_pending[transaction_id]
            self._rotation_completed[transaction_id] = (
                installation_id,
                new_hash,
                now + 300,
            )
            self._credentials[installation_id] = rotated
            try:
                self._persist()
            except Exception:
                del self._rotation_completed[transaction_id]
                self._rotation_pending[transaction_id] = pending
                self._credentials[installation_id] = credential
                raise
            return True

    def consume_pairing(
        self, code: str, installation_id: str, access_key: bytes
    ) -> bool:
        code_hash = digest(code)
        key_hash = digest(access_key)
        with self._lock:
            pairing = self._pairings.get(code_hash)
            if pairing is None:
                return False
            del self._pairings[code_hash]
            if time.time() >= pairing.expires_at:
                return False
            if installation_id in self._credentials:
                return False
            credential = Credential(
                installation_id=installation_id,
                key_hash=key_hash,
                protocol_major=1,
            )
            self._credentials[installation_id] = credential
            try:
                self._persist()
            except Exception:
                del self._credentials[installation_id]
                self._pairings[code_hash] = pairing
                raise
            return True

    def authenticate(self, installation_id: str, access_key: bytes) -> bool:
        with self._lock:
            credential = self._credentials.get(installation_id)
            return (
                credential is not None
                and not credential.revoked
                and secrets.compare_digest(credential.key_hash, digest(access_key))
            )

    def revoke(self, installation_id: str) -> bool:
        with self._lock:
            credential = self._credentials.get(installation_id)
            if credential is None:
                return False
            revoked = Credential(
                installation_id=credential.installation_id,
                key_hash=credential.key_hash,
                protocol_major=credential.protocol_major,
                revoked=True,
            )
            self._credentials[installation_id] = revoked
            try:
                self._persist()
            except Exception:
                self._credentials[installation_id] = credential
                raise
            return True

    def remove_expired_pairings(self, now: float | None = None) -> int:
        current = time.time() if now is None else now
        with self._lock:
            expired = [
                code_hash
                for code_hash, pairing in self._pairings.items()
                if current >= pairing.expires_at
            ]
            for code_hash in expired:
                del self._pairings[code_hash]
            return len(expired)
