import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    ".venv-linux",
    ".test-python",
    ".test-tmp",
    ".kioku",
    "dist",
    "build",
}


def _run(*arguments: str) -> None:
    command = [sys.executable, *arguments]
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def _source_files(suffixes: set[str]) -> list[Path]:
    matches = []
    for current, directories, filenames in os.walk(ROOT):
        directories[:] = [
            name for name in directories if name not in EXCLUDED_DIRECTORIES
        ]
        directory = Path(current)
        matches.extend(
            directory / filename
            for filename in filenames
            if Path(filename).suffix.lower() in suffixes
        )
    return matches


def _validate_json_and_yaml() -> None:
    import yaml

    json_files = _source_files({".json"})
    yaml_files = _source_files({".yaml", ".yml"})
    for path in json_files:
        json.loads(path.read_text(encoding="utf-8"))
    for path in yaml_files:
        yaml.safe_load(path.read_text(encoding="utf-8"))
    workflows = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    if {path.name for path in workflows} != {"ci.yml", "build.yml"}:
        raise ValueError("Exactly the two manual workflows are required")
    for path in workflows:
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        triggers = workflow.get("on", workflow.get(True))
        if not isinstance(triggers, dict) or set(triggers) != {"workflow_dispatch"}:
            raise ValueError(f"Workflow is not manual-only: {path.name}")
    print(f"Validated {len(json_files)} JSON and {len(yaml_files)} YAML files")


def main() -> int:
    _run(
        "-m",
        "compileall",
        "-q",
        "engine",
        "tests",
        "integration/custom_components/adaptive_home_intelligence",
        "scripts",
    )
    _run(
        "-m",
        "ruff",
        "check",
        "engine",
        "tests",
        "integration/custom_components/adaptive_home_intelligence",
        "scripts",
    )
    _run("-m", "pytest", "-q", "tests")
    _run("scripts/build_package.py")
    _validate_json_and_yaml()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
