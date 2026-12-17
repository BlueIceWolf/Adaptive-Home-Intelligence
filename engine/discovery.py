import ipaddress
import json
import logging
import os
import socket
import ssl
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from zeroconf import IPVersion, ServiceInfo, Zeroconf

LOGGER = logging.getLogger(__name__)
SUPERVISOR_URL = "http://supervisor"
SUPERVISOR_TIMEOUT_SECONDS = 5


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(ProxyHandler({}), _RejectRedirects()).open


def publish_zeroconf(engine_id: str, port: int) -> tuple[Zeroconf, ServiceInfo] | None:
    addresses: set[bytes] = set()
    for info in socket.getaddrinfo(socket.gethostname(), None):
        try:
            address = ipaddress.ip_address(info[4][0])
        except ValueError:
            continue
        if not address.is_loopback and not address.is_unspecified:
            addresses.add(address.packed)
    if not addresses:
        return None

    zeroconf = Zeroconf(ip_version=IPVersion.All)
    service = ServiceInfo(
        "_ahi._tcp.local.",
        f"AHI Engine {engine_id}._ahi._tcp.local.",
        addresses=sorted(addresses),
        port=port,
        properties={"engine_id": engine_id, "protocol": "1"},
        server=f"{engine_id}.local.",
    )
    zeroconf.register_service(service)
    return zeroconf, service


def unregister_zeroconf(
    published: tuple[Zeroconf, ServiceInfo] | None,
) -> None:
    if published is None:
        return
    zeroconf, service = published
    zeroconf.unregister_service(service)
    zeroconf.close()


def _supervisor_request(
    token: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request(
        f"{SUPERVISOR_URL}{path}",
        data=body,
        headers=headers,
        method=method,
    )
    with urlopen(request, timeout=SUPERVISOR_TIMEOUT_SECONDS) as response:
        body = response.read(64 * 1024 + 1)
        if len(body) > 64 * 1024:
            raise ValueError("Supervisor response exceeds size limit")
        data = json.loads(body)
    if not isinstance(data, dict) or data.get("result") != "ok":
        raise ValueError("Supervisor returned an unsuccessful response")
    response_data = data.get("data")
    if not isinstance(response_data, dict):
        raise TypeError("Supervisor returned an invalid response envelope")
    return response_data


def _remove_registration(token: str, registration_id: str) -> None:
    try:
        _supervisor_request(token, "DELETE", f"/discovery/{registration_id}")
    except HTTPError as error:
        if error.code != 404:
            raise


def register_supervisor_discovery(
    token: str,
    engine_id: str,
    port: int,
    registration_path: Path,
) -> str:
    if registration_path.exists():
        previous_id = registration_path.read_text(encoding="ascii").strip()
        try:
            uuid.UUID(previous_id)
        except ValueError as error:
            raise ValueError("Stored Supervisor discovery ID is invalid") from error
        _remove_registration(token, previous_id)
        registration_path.unlink()

    last_error: OSError | ValueError | TypeError | KeyError | None = None
    for attempt in range(5):
        try:
            app_info = _supervisor_request(token, "GET", "/addons/self/info")
            host = app_info.get("hostname")
            if not isinstance(host, str) or not host:
                raise ValueError("Supervisor app hostname is missing")
            response_data = _supervisor_request(
                token,
                "POST",
                "/discovery",
                {
                    "service": "adaptive_home_intelligence",
                    "config": {
                        "host": host,
                        "port": port,
                        "engine_id": engine_id,
                    },
                },
            )
            registration_id = response_data.get("uuid")
            if not isinstance(registration_id, str):
                raise TypeError("Supervisor discovery response has no UUID")
            uuid.UUID(registration_id)
            temporary = registration_path.with_suffix(".tmp")
            temporary.write_text(registration_id, encoding="ascii")
            os.chmod(temporary, 0o600)
            temporary.replace(registration_path)
            os.chmod(registration_path, 0o600)
            return registration_id
        except (HTTPError, URLError, OSError, ValueError, TypeError, KeyError) as error:
            last_error = error
            if attempt < 4:
                time.sleep(2**attempt)

    raise RuntimeError("Supervisor discovery registration failed") from last_error


def unregister_supervisor_discovery(
    token: str,
    registration_path: Path,
) -> None:
    if not registration_path.exists():
        return
    registration_id = registration_path.read_text(encoding="ascii").strip()
    uuid.UUID(registration_id)
    _remove_registration(token, registration_id)
    registration_path.unlink()


def verify_local_health(
    port: int,
    engine_id: str,
    certificate_path: Path,
) -> None:
    import http.client

    context = ssl.create_default_context(cafile=str(certificate_path))
    connection = http.client.HTTPSConnection(
        "localhost",
        port,
        context=context,
        timeout=SUPERVISOR_TIMEOUT_SECONDS,
    )
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        data = json.loads(response.read())
        if (
            response.status != 200
            or not isinstance(data, dict)
            or data.get("engine_id") != engine_id
        ):
            raise RuntimeError("Engine health verification failed")
    finally:
        connection.close()
