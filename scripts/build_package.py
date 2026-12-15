import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist"


def create_integration_package() -> tuple[Path, str]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    archive = OUTPUT / "adaptive_home_intelligence.zip"
    source = ROOT / "integration" / "custom_components" / "adaptive_home_intelligence"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(
        archive,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as package:
        for path in sorted(source.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                package.write(
                    path,
                    f"custom_components/adaptive_home_intelligence/{path.relative_to(source)}",
                )
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (OUTPUT / "adaptive_home_intelligence.zip.sha256").write_text(
        f"{digest}  adaptive_home_intelligence.zip\n",
        encoding="utf-8",
    )
    return archive, digest


def check_versions() -> None:
    manifest = json.loads(
        (
            ROOT
            / "integration"
            / "custom_components"
            / "adaptive_home_intelligence"
            / "manifest.json"
        ).read_text(encoding="utf-8")
    )
    app = (
        ROOT / "apps" / "ahi_engine" / "config.yaml"
    ).read_text(encoding="utf-8")
    health = (
        ROOT / "engine" / "health.py"
    ).read_text(encoding="utf-8")
    version = manifest["version"]
    if f'version: "{version}"' not in app:
        raise RuntimeError("Core and app versions differ")
    if f'ENGINE_VERSION = "{version}"' not in health:
        raise RuntimeError("Engine and app/Core versions differ")


def main() -> int:
    check_versions()
    archive, digest = create_integration_package()
    print(f"{archive} {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
