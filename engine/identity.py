import json
import os
import uuid
from pathlib import Path


def load_or_create_engine_id(data_directory: Path) -> str:
    data_directory.mkdir(parents=True, exist_ok=True)
    identity_path = data_directory / "engine_identity.json"
    if identity_path.exists():
        data = json.loads(identity_path.read_text(encoding="utf-8"))
        engine_id = data.get("engine_id") if isinstance(data, dict) else None
        if isinstance(engine_id, str) and engine_id and len(engine_id) <= 128:
            os.chmod(identity_path, 0o600)
            return engine_id
        raise ValueError("Stored Engine identity is invalid")

    engine_id = str(uuid.uuid4())
    temporary = identity_path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({"engine_id": engine_id}, sort_keys=True),
        encoding="utf-8",
    )
    os.chmod(temporary, 0o600)
    temporary.replace(identity_path)
    os.chmod(identity_path, 0o600)
    return engine_id
