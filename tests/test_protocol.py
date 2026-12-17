import json
from pathlib import Path

from jsonschema import Draft202012Validator

from engine.health import ENGINE_VERSION, health_response

PROTOCOL = Path(__file__).resolve().parents[1] / "protocol"


def test_schemas_and_production_responses():
    for path in PROTOCOL.glob("*.schema.json"):
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))
    health = health_response("engine-1")
    protocol = {
        "engine_version": ENGINE_VERSION,
        "engine_id": "engine-1",
        "protocol": {"major": 1, "minor": 0},
        "capabilities": [],
    }
    for filename, payload in (("health", health), ("protocol", protocol)):
        schema = json.loads((PROTOCOL / f"{filename}.schema.json").read_text())
        Draft202012Validator(schema).validate(payload)
