import socket
from typing import Any

try:
    from zeroconf import IPVersion, ServiceInfo, Zeroconf
except ImportError:
    IPVersion = None
    ServiceInfo = None
    Zeroconf = None


def publish_zeroconf(engine_id: str, port: int) -> Any:
    if Zeroconf is None or ServiceInfo is None:
        return None
    addresses: list[bytes] = []
    for info in socket.getaddrinfo(socket.gethostname(), None):
        address = info[4][0]
        try:
            import ipaddress

            parsed = ipaddress.ip_address(address)
            if parsed.is_loopback or parsed.is_unspecified:
                continue
            addresses.append(parsed.packed)
        except ValueError:
            continue
    if not addresses:
        return None
    zeroconf = Zeroconf(ip_version=IPVersion.All)
    info = ServiceInfo(
        "_ahi._tcp.local.",
        f"AHI Engine {engine_id}._ahi._tcp.local.",
        addresses=addresses,
        port=port,
        properties={
            "engine_id": engine_id,
            "protocol": "1",
        },
        server=f"{engine_id}.local.",
    )
    zeroconf.register_service(info)
    return (zeroconf, info)


def unregister_zeroconf(published: Any) -> None:
    if published is None:
        return
    zeroconf, info = published
    zeroconf.unregister_service(info)
    zeroconf.close()
