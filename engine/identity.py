import os
import uuid
from pathlib import Path

from engine.storage import JsonStore


def load_or_create_engine_id(data_directory: Path) -> str:
    data_directory.mkdir(parents=True, exist_ok=True)
    identity_path = data_directory / "engine_identity.json"
    if identity_path.exists():
        data = JsonStore(identity_path).read()
        engine_id = data.get("engine_id") if isinstance(data, dict) else None
        if isinstance(engine_id, str) and engine_id and len(engine_id) <= 128:
            os.chmod(identity_path, 0o600)
            return engine_id
        raise ValueError("Stored Engine identity is invalid")

    engine_id = str(uuid.uuid4())
    JsonStore(identity_path).write({"engine_id": engine_id})
    return engine_id
