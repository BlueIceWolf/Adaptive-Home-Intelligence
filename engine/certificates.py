import ipaddress
import os
import subprocess
from pathlib import Path


def certificate_fingerprint(certificate: Path) -> str:
    result = subprocess.run(
        [
            "openssl",
            "x509",
            "-in",
            str(certificate),
            "-noout",
            "-fingerprint",
            "-sha256",
        ],
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    output = result.stdout.strip()
    prefix = "sha256 Fingerprint="
    if prefix.lower() in output.lower():
        fingerprint = output.split("=", 1)[1].strip()
        return fingerprint.replace(":", "").lower()
    raise ValueError("Unable to calculate certificate fingerprint")


def ensure_certificate(directory: Path, hostnames: list[str]) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    certificate = directory / "server.crt"
    private_key = directory / "server.key"
    if certificate.exists() and private_key.exists():
        try:
            subprocess.run(
                ["openssl", "x509", "-in", str(certificate), "-noout", "-checkend", "2592000"],
                check=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.run(
                ["openssl", "pkey", "-in", str(private_key), "-noout", "-check"],
                check=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            os.chmod(private_key, 0o600)
            os.chmod(certificate, 0o600)
            return certificate, private_key
        except subprocess.CalledProcessError:
            certificate.unlink(missing_ok=True)
            private_key.unlink(missing_ok=True)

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
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    os.chmod(private_key, 0o600)
    config.unlink(missing_ok=True)
    return certificate, private_key
