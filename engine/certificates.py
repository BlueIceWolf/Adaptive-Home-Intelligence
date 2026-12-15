import ipaddress
import os
import subprocess
from pathlib import Path


def ensure_certificate(directory: Path, hostnames: list[str]) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    certificate = directory / "server.crt"
    private_key = directory / "server.key"
    if certificate.exists() and private_key.exists():
        return certificate, private_key

    names = [name for name in hostnames if name]
    subject_alt_names = []
    for name in names:
        try:
            ipaddress.ip_address(name)
            subject_alt_names.append(f"IP:{name}")
        except ValueError:
            subject_alt_names.append(f"DNS:{name}")
    subject_alt_names.extend(["DNS:localhost", "IP:127.0.0.1", "IP:::1"])
    config = directory / "openssl.cnf"
    config.write_text(
        "[req]\n"
        "distinguished_name=req_distinguished_name\n"
        "x509_extensions=v3_req\n"
        "prompt=no\n"
        "[req_distinguished_name]\n"
        "CN=localhost\n"
        "[v3_req]\n"
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n"
        "subjectAltName="
        + ",".join(dict.fromkeys(subject_alt_names))
        + "\n",
        encoding="utf-8",
    )
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-sha256",
            "-days",
            "365",
            "-nodes",
            "-keyout",
            str(private_key),
            "-out",
            str(certificate),
            "-config",
            str(config),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    os.chmod(private_key, 0o600)
    config.unlink(missing_ok=True)
    return certificate, private_key
