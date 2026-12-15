import hashlib
import json
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path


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


class PairingStore:
    def __init__(self, storage_path: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._pairings: dict[str, PairingSecret] = {}
        self._credentials: dict[str, Credential] = {}
        self._storage_path = storage_path
        if storage_path is not None:
            storage_path.parent.mkdir(parents=True, exist_ok=True)
            self._load()

    def _load(self) -> None:
        if self._storage_path is None or not self._storage_path.exists():
            return
        with self._storage_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        for installation_id, key_hash in data.get("credentials", {}).items():
            if isinstance(key_hash, str) and isinstance(installation_id, str):
                self._credentials[installation_id] = Credential(
                    installation_id=installation_id,
                    key_hash=key_hash,
                    protocol_major=1,
                    revoked=False,
                )

    def _persist(self) -> None:
        if self._storage_path is None:
            return
        data = {
            "credentials": {
                installation_id: credential.key_hash
                for installation_id, credential in self._credentials.items()
                if not credential.revoked
            }
        }
        temporary = self._storage_path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, sort_keys=True)
            handle.flush()
            import os

            os.fsync(handle.fileno())
        temporary.replace(self._storage_path)

    def create_pairing(self) -> tuple[str, float]:
        code = generate_pairing_code()
        expires_at = time.time() + PAIRING_TTL_SECONDS
        with self._lock:
            self._pairings[digest(code)] = PairingSecret(digest(code), expires_at)
        return code, expires_at

    def consume_pairing(self, code: str, installation_id: str, access_key: bytes) -> bool:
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
            self._credentials[installation_id] = Credential(
                installation_id=installation_id,
                key_hash=key_hash,
                protocol_major=1,
            )
            self._persist()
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
            self._credentials[installation_id] = Credential(
                installation_id=credential.installation_id,
                key_hash=credential.key_hash,
                protocol_major=credential.protocol_major,
                revoked=True,
            )
            self._persist()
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
