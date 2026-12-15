"""Public health response without installation-specific information."""

ENGINE_VERSION = "0.1.0-alpha.1"
PROTOCOL_MAJOR = 1
PROTOCOL_MINOR = 0


def health_response() -> dict[str, object]:
    return {
        "status": "ok",
        "engine_version": ENGINE_VERSION,
        "protocol": {"major": PROTOCOL_MAJOR, "minor": PROTOCOL_MINOR},
    }
