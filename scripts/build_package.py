import ast
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist"
SOURCE = ROOT / "integration/custom_components/adaptive_home_intelligence"


def integration_files(source: Path) -> list[Path]:
    files = list(source.glob("*.py"))
    files.extend(source / name for name in ("manifest.json", "strings.json", "energy-panel.js"))
    files.extend(
        source / "translations" / f"{language}.json" for language in ("de", "en")
    )
    if any(not path.is_file() or path.is_symlink() for path in files):
        raise ValueError("Integration package source is missing or is a symbolic link")
    return sorted(files)


def _write_package(archive: Path, files: list[tuple[Path, str]]) -> tuple[Path, str]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as package:
        for path, archive_path in sorted(files, key=lambda item: item[1]):
            info = zipfile.ZipInfo(archive_path, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, path.read_bytes().replace(b"\r\n", b"\n"))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_name(archive.name + ".sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="utf-8"
    )
    return archive, digest


def create_integration_package() -> tuple[Path, str]:
    manifest = json.loads((SOURCE / "manifest.json").read_text(encoding="utf-8"))
    files = [
        (
            path,
            "custom_components/adaptive_home_intelligence/"
            + path.relative_to(SOURCE).as_posix(),
        )
        for path in integration_files(SOURCE)
    ]
    files.append((ROOT / "LICENSE", "LICENSE"))
    return _write_package(
        OUTPUT / f"adaptive_home_intelligence-{manifest['version']}.zip", files
    )


def create_hacs_package() -> tuple[Path, str]:
    files = [
        (path, path.relative_to(SOURCE).as_posix())
        for path in integration_files(SOURCE)
    ]
    files.append((ROOT / "LICENSE", "LICENSE"))
    return _write_package(OUTPUT / "adaptive_home_intelligence-hacs.zip", files)


def _constant(path: Path, name: str) -> str:
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name
            for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError(f"Missing version constant: {name}")


def check_versions() -> None:
    import yaml

    manifest = json.loads((SOURCE / "manifest.json").read_text(encoding="utf-8"))
    root_manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    if root_manifest != manifest:
        raise ValueError("HACS manifest metadata must match the integration manifest")
    core_version = _constant(SOURCE / "const.py", "CORE_VERSION")
    engine_version = _constant(ROOT / "engine/health.py", "ENGINE_VERSION")
    app = yaml.safe_load(
        (ROOT / "apps/ahi_engine/config.yaml").read_text(encoding="utf-8")
    )
    if core_version != manifest["version"] or engine_version != app["version"]:
        raise ValueError("Component version metadata does not match its implementation")
    for version in (core_version, engine_version):
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.]+)?", version):
            raise ValueError("Invalid component version")


def main() -> int:
    check_versions()
    for builder in (create_integration_package, create_hacs_package):
        archive, digest = builder()
        print(f"{archive} {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
