import json
from typing import Any

import aiohttp

MAX_RESPONSE_BYTES = 64 * 1024


async def read_json(response: aiohttp.ClientResponse) -> dict[str, Any]:
    body = bytearray()
    async for chunk in response.content.iter_chunked(4096):
        body.extend(chunk)
        if len(body) > MAX_RESPONSE_BYTES:
            raise aiohttp.ClientError("Engine response exceeds size limit")
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError) as error:
        raise aiohttp.ClientError("Invalid Engine JSON response") from error
    if not isinstance(payload, dict):
        raise aiohttp.ClientError("Engine response must be an object")
    return payload


def validate_identity(payload: dict[str, Any], engine_id: str | None = None) -> str:
    identity = payload.get("engine_id")
    version = payload.get("engine_version")
    protocol = payload.get("protocol")
    if (
        not isinstance(identity, str)
        or not 1 <= len(identity) <= 128
        or (engine_id is not None and identity != engine_id)
        or not isinstance(version, str)
        or not 1 <= len(version) <= 128
        or not isinstance(protocol, dict)
        or set(protocol) != {"major", "minor"}
        or type(protocol["major"]) is not int
        or protocol["major"] != 1
        or type(protocol["minor"]) is not int
        or protocol["minor"] < 0
    ):
        raise aiohttp.ClientError("Invalid or incompatible Engine identity")
    return identity


def validate_protocol(payload: dict[str, Any], engine_id: str) -> None:
    validate_identity(payload, engine_id)
    capabilities = payload.get("capabilities")
    if (
        set(payload) != {"engine_id", "engine_version", "protocol", "capabilities"}
        or not isinstance(capabilities, list)
        or len(capabilities) > 64
        or any(not isinstance(item, str) or len(item) > 128 for item in capabilities)
    ):
        raise aiohttp.ClientError("Invalid Engine protocol response")
