import json
import os
from pathlib import Path

from engine.discovery import verify_local_health


def main() -> None:
    directory = Path(os.getenv("AHI_DATA_DIR", "/data"))
    identity = json.loads(
        (directory / "engine_identity.json").read_text(encoding="utf-8")
    )
    verify_local_health(
        int(os.getenv("AHI_PORT", "8443")),
        identity["engine_id"],
        directory / "certificates/server.crt",
    )


if __name__ == "__main__":
    main()
