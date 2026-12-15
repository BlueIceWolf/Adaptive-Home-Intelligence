"""Public health response without installation-specific information."""

ENGINE_VERSION = "0.1.0-alpha.1"
PROTOCOL_MAJOR = 1
PROTOCOL_MINOR = 0


def health_response(engine_id: str | None = None) -> dict[str, object]:
    response: dict[str, object] = {
        "status": "ok",
        "engine_version": ENGINE_VERSION,
        "protocol": {"major": PROTOCOL_MAJOR, "minor": PROTOCOL_MINOR},
    }
    if engine_id is not None:
        response["engine_id"] = engine_id
    return response
