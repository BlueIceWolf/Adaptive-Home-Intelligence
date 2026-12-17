import json
import logging
import os
import signal
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

from engine.certificates import certificate_fingerprint, ensure_certificate
from engine.discovery import (
    publish_zeroconf,
    register_supervisor_discovery,
    unregister_supervisor_discovery,
    unregister_zeroconf,
    verify_local_health,
)
from engine.identity import load_or_create_engine_id
from engine.pairing import PairingStore, generate_pairing_code
from engine.server import EngineServer, create_tls_context
from engine.storage import JsonStore

LOGGER = logging.getLogger(__name__)


def _runtime_settings(
    data_directory: Path,
) -> tuple[str, int, bool, str | None, str | None]:
    supervisor_token = os.getenv("SUPERVISOR_TOKEN")
    if supervisor_token:
        options_path = data_directory / "options.json"
        if not options_path.is_file():
            raise RuntimeError("Supervisor options file is missing")
        with options_path.open("r", encoding="utf-8") as handle:
            options = json.load(handle)
        if not isinstance(options, dict):
            raise ValueError("Supervisor options must be a JSON object")
        pairing_enabled = options.get("pairing_enabled", False)
        pairing_code = options.get("pairing_code", "")
        if not isinstance(pairing_enabled, bool) or not isinstance(pairing_code, str):
            raise ValueError("Supervisor pairing options have invalid types")
        if pairing_enabled and not pairing_code:
            raise ValueError("Set pairing_code in app options before enabling pairing")
        return "0.0.0.0", 8443, pairing_enabled, pairing_code or None, supervisor_token

    pairing_enabled = os.getenv("AHI_PAIRING_ENABLED", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    return (
        os.getenv("AHI_HOST", "0.0.0.0"),
        int(os.getenv("AHI_PORT", "8443")),
        pairing_enabled,
        os.getenv("AHI_PAIRING_CODE") or None,
        None,
    )


def _check_health(port: int, engine_id: str, certificate: Path) -> None:
    verify_local_health(port, engine_id, certificate)


def run() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    data_directory = Path(os.getenv("AHI_DATA_DIR", "/data"))
    host, port, pairing_enabled, pairing_code, supervisor_token = _runtime_settings(
        data_directory
    )
    engine_id = load_or_create_engine_id(data_directory)
    certificate_directory = data_directory / "certificates"
    hostname = os.getenv("AHI_HOSTNAME", "localhost")

    certificate, private_key = ensure_certificate(certificate_directory, [hostname])
    if pairing_enabled and pairing_code is None:
        pairing_code = generate_pairing_code()
        JsonStore(data_directory / "pairing_authorization.json").write(
            {
                "code": pairing_code,
                "expires_at": int(time.time()) + 300,
            }
        )
        LOGGER.info(
            "Temporary pairing authorization is stored in the private data directory"
        )
    if pairing_enabled and (
        not pairing_code.isascii() or not 16 <= len(pairing_code) <= 128
    ):
        raise ValueError("Administrator code must contain 16 to 128 ASCII characters")
    if pairing_enabled:
        LOGGER.info(
            "Engine certificate SHA-256 fingerprint: %s",
            certificate_fingerprint(certificate),
        )
    if not pairing_enabled:
        (data_directory / "pairing_authorization.json").unlink(missing_ok=True)
    pairing_store = PairingStore(data_directory / "pairings.json")
    if pairing_enabled and pairing_code is None:
        raise ValueError("Pairing is enabled but no administrator code is configured")
    server = EngineServer(
        (host, port),
        pairing_store,
        pairing_codes_enabled=pairing_enabled,
        pairing_admin_code=pairing_code,
        engine_id=engine_id,
    )
    server.socket.settimeout(10)
    server.socket = create_tls_context(certificate, private_key).wrap_socket(
        server.socket, server_side=True, do_handshake_on_connect=False
    )

    stop_event = threading.Event()

    def stop_server(_signum: int, _frame: object) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, stop_server)
    signal.signal(signal.SIGINT, stop_server)
    server_thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.5},
        daemon=True,
    )
    server_thread.start()
    published = None
    try:
        _check_health(port, engine_id, certificate)
        LOGGER.info("Engine HTTPS health check succeeded")
        try:
            published = publish_zeroconf(engine_id, port)
        except (OSError, RuntimeError) as error:
            LOGGER.warning("Zeroconf publication failed: %s", error)
        if supervisor_token:
            try:
                register_supervisor_discovery(
                    supervisor_token,
                    engine_id,
                    port,
                    data_directory / "supervisor_discovery_id",
                )
                LOGGER.info("Supervisor discovery registered")
            except (OSError, RuntimeError, ValueError) as error:
                LOGGER.warning("Supervisor discovery failed: %s", error)
        stop_event.wait()
    finally:
        if supervisor_token:
            try:
                unregister_supervisor_discovery(
                    supervisor_token,
                    data_directory / "supervisor_discovery_id",
                )
            except (HTTPError, URLError, OSError, RuntimeError, ValueError) as error:
                LOGGER.warning("Supervisor discovery cleanup failed: %s", error)
        try:
            unregister_zeroconf(published)
        except (OSError, RuntimeError) as error:
            LOGGER.warning("Zeroconf cleanup failed: %s", error)
        (data_directory / "pairing_authorization.json").unlink(missing_ok=True)
        server.shutdown()
        server_thread.join(timeout=5)
        server.server_close()


if __name__ == "__main__":
    run()
