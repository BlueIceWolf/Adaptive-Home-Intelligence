import os
import signal
import threading
from pathlib import Path

from engine.certificates import ensure_certificate
from engine.identity import load_or_create_engine_id
from engine.pairing import PairingStore
from engine.server import EngineServer, create_tls_context
from engine.discovery import publish_zeroconf, unregister_zeroconf


def run() -> None:
    host = os.getenv("AHI_HOST", "0.0.0.0")
    port = int(os.getenv("AHI_PORT", "8443"))
    data_directory = Path(os.getenv("AHI_DATA_DIR", "/data"))
    certificate_directory = data_directory / "certificates"
    hostname = os.getenv("AHI_HOSTNAME", "localhost")

    certificate, private_key = ensure_certificate(
        certificate_directory, [hostname]
    )
    pairing_store = PairingStore(data_directory / "pairings.json")
    pairing_enabled = os.getenv("AHI_PAIRING_ENABLED", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    server = EngineServer(
        (host, port),
        pairing_store,
        pairing_codes_enabled=pairing_enabled,
        pairing_admin_code=os.getenv("AHI_PAIRING_CODE") or None,
        engine_id=load_or_create_engine_id(data_directory),
    )
    server.socket.settimeout(10)
    server.socket = create_tls_context(certificate, private_key).wrap_socket(
        server.socket, server_side=True
    )

    stop_event = threading.Event()

    def stop_server(signum: int, frame: object) -> None:
        stop_event.set()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop_server)
    signal.signal(signal.SIGINT, stop_server)
    published = publish_zeroconf(
        server.engine_id,
        port,
    )
    server.serve_forever(poll_interval=0.5)
    unregister_zeroconf(published)
    server.server_close()
    stop_event.set()


if __name__ == "__main__":
    run()
