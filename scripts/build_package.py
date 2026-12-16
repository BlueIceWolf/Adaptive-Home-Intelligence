import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist"


def integration_files(source: Path) -> list[Path]:
    files = list(source.glob("*.py"))
    files.extend(source / name for name in ("manifest.json", "strings.json"))
    files.extend(
        source / "translations" / f"{language}.json" for language in ("de", "en")
    )
    if any(not path.is_file() or path.is_symlink() for path in files):
        raise ValueError("Integration package source is missing or is a symbolic link")
    return sorted(files)


def create_integration_package() -> tuple[Path, str]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    source = ROOT / "integration" / "custom_components" / "adaptive_home_intelligence"
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    archive = OUTPUT / f"adaptive_home_intelligence-{manifest['version']}.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(
        archive,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as package:
        files = [
            (
                path,
                (
                    "custom_components/adaptive_home_intelligence/"
                    f"{path.relative_to(source).as_posix()}"
                ),
            )
            for path in integration_files(source)
        ]
        files.append((ROOT / "LICENSE", "LICENSE"))
        for path, archive_path in sorted(files, key=lambda item: item[1]):
            info = zipfile.ZipInfo(archive_path, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, path.read_bytes())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (OUTPUT / f"{archive.name}.sha256").write_text(
        f"{digest}  {archive.name}\n",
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
    app = (ROOT / "apps" / "ahi_engine" / "config.yaml").read_text(encoding="utf-8")
    health = (ROOT / "engine" / "health.py").read_text(encoding="utf-8")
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
