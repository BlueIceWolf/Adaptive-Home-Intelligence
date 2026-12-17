import ipaddress
from urllib.parse import urlsplit


def discovery_https_url(host: str, port: int) -> str:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if address.version == 6:
            host = f"[{host}]"
    return validate_https_url(f"https://{host}:{port}")


def validate_https_url(value: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("URL is required")
    parsed = urlsplit(value)
    if parsed.scheme.lower() != "https":
        raise ValueError("Only HTTPS URLs are allowed")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("User information is not allowed in URLs")
    if not parsed.hostname:
        raise ValueError("Hostname is required")
    if parsed.query or parsed.fragment:
        raise ValueError("Query strings and fragments are not allowed")
    if parsed.path not in ("", "/"):
        raise ValueError("A base URL must not contain a path")
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError("Invalid port")
    host = parsed.hostname
    try:
        parsed_ip = ipaddress.ip_address(host)
        if parsed_ip.version == 6:
            host = f"[{host}]"
    except ValueError:
        pass
    if parsed.port:
        return f"https://{host}:{parsed.port}"
    return f"https://{host}"
