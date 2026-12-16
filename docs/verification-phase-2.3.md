# Phase 2.3 verification record

Date: 2026-12-16. Classification: **not ready for a practical test** (Noch nicht bereit für einen praktischen Test).

This records fresh results from this phase. Previous 27-test results are not used as evidence for these changes. The implementation and additional HA assertions remain subject to Linux verification; no HA OS acceptance is claimed.

## Repository audit

The supplied workspace contained no checkout. A clean checkout was created under `work/Adaptive-Home-Intelligence`, on `foundation/manual-verification`, initially matching remote commit `9829a9f580613ef8596fba07d35d1a34f4cddc1a`. There were no pre-existing local changes or local-only commits in this checkout. Only the development branch and `main` were advertised. A final fetch confirmed the starting development head had not changed during the work.

PR [#1](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/pull/1) was open, draft and unmerged. `main` was `03cba5e9f4d39f9d952c01cb16ab3e21ca5a0b22` and had no workflows. The initial development head had zero workflow runs; the repository had no Actions artifacts and no releases. No workflows, releases or image publications were started by this phase.

The old [failed run](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/actions/runs/49621394548) references `cb14a594a5c1176eb1dafd68993681c46948d050` and reports zero jobs. Parsing that commit's workflow locally reproduces a YAML `ScannerError` at line 32, column 48, in the unindented Python block. Job logs/annotations were not available, so this is a reproduced source defect consistent with the zero-job failure, not a quoted GitHub diagnostic. Both current workflows parse, contain only `workflow_dispatch`, and retain false publication/ARM64 defaults. This is not a successful Actions run.

## Actual environment

| Item | Observed value |
|---|---|
| Host | Windows 11, build 26300, AMD64; PowerShell |
| Test Python | CPython 3.13.12, project-local `.venv` |
| Home Assistant installed/executed | None in this phase |
| Required HA test target | HA 2026.10.4 with pytest-homeassistant-custom-component 0.13.375 |
| Required Linux Python | 3.14.2+ in the 3.14 series, confirmed by package metadata |
| Available WSL | WSL2 Docker Desktop system distribution only; Linux kernel 6.18.58.1; no Python |
| Docker client | 28.3.2, desktop-linux context |
| Docker daemon | Did not become available after the approved Desktop start attempt |

Installing `requirements-dev.txt` with Python 3.13 fails correctly: HA 2026.10.4 requires Python >=3.14.2. The workflow interpreter was corrected to 3.14. The dependency pins were not weakened and the Windows system Python was not modified.

Ubuntu installation (`wsl --install -d Ubuntu --no-launch`) failed with `Wsl/InstallDistro/ERROR_DISK_FULL`. The isolated Python 3.14 download/extraction also failed with OS error 112. C: had approximately 306 MiB free at that point. A separate data drive had space; using a new test directory there requires the pending user location approval. Docker's internal distribution was not repurposed as a development OS. The earlier native-Windows `fcntl` issue remains a platform reason to require Linux, not a successfully repeated full-HA test in this phase.

## Fresh verification results

| Check | Result |
|---|---|
| `python scripts/verify.py` | Failed at test collection; 1 collection error, `ModuleNotFoundError: homeassistant`; no full-suite pass |
| Python compilation | Passed |
| Ruff | Passed |
| Separately executable tests | **39 passed**, **10 subtests passed**, **0 failed** |
| HA tests in `test_config_flow_e2e.py` | **5 not executable** in the available environment; not skipped to hide failures |
| Actual TLS/Engine network tests | **4 passed**: TLS 1.3 pairing/restart/rotation; revoked-key recovery across restart; incomplete handshake isolation; untrusted certificate rejection |
| Full productive Core-to-Engine HA flow | Not executed; the HA environment is blocked |
| Client response negatives | Malformed/oversized real local fixture responses rejected; wrong Engine ID, incompatible/bool protocol versions and invalid capabilities rejected. These fixtures are not a full Engine E2E claim |
| Supervisor | Registration/envelope/re-registration/cleanup tests and actual redirect-refusal test passed; no real Supervisor installation tested |
| JSON/YAML | 8 JSON and 5 YAML files parsed; exactly two manual-only workflows checked |
| Protocol | JSON Schema definitions validated and production health response checked against the corrected schema |
| Packaging | Complete expected 15-file archive, direct `/config` layout, allowlisted contents, license and translations; deterministic twice |
| Bash syntax | `bash -n` passed for both verification/smoke scripts |
| Container build | Attempted; Docker returned no build output within 30 seconds; that CLI attempt was stopped. No tested image produced |
| Container smoke | Present and syntax-checked, **not run** without a working daemon/image |
| ARM64 | Not run |
| HA OS | Not installed/tested |
| Git whitespace | `git diff --check` passed |

The Windows subset command was `python -m pytest -q tests --ignore=tests/test_config_flow_e2e.py`; it is additional partial evidence only. The full script was also run without exclusions and its collection failure is retained above. Initial sandbox-only Windows file replacement failures (WinError 650) disappeared when the same persistence tests were rerun outside the sandbox; the implementation's atomic replacement checks were retained.

The test harness's required `asyncio_mode = auto` is now explicit. The HA test uses executor jobs for certificate/file/server work and checks all nine real entities after setup. These HA assertions have not run. TLS version is checked on the actual HTTPS socket by the dedicated TLS test; the HA test no longer assumes aiohttp keeps a released response connection attached.

## Package

`dist/adaptive_home_intelligence-0.1.0-alpha.1.zip`

SHA-256: `052a76572ed20cdddf177051d9f5b7b66a081da70a3f0ed314839254117a6477`

Two unchanged-source builds produced the same digest, and the package test compares the full bytes. The paired `.sha256` file is generated. The ZIP has `custom_components/adaptive_home_intelligence/` at its root plus `LICENSE`; it can be extracted directly into HA's configuration directory. Source/private keys, environment files, local config files, caches, engine data and developer environments are excluded. This packaging validation is not a Home Assistant installation test.

The package is a local development artifact, not a published release. A read-only registry lookup for `ghcr.io/blueicewolf/ahi-engine:0.1.0-alpha.1` returned `denied`; public availability is not established, and absence versus registry privacy cannot be inferred from that response alone.

## Concrete corrections

- Corrected workflow Python 3.13 to 3.14 for the pinned HA version; retained the Engine-only Python 3.13 container runtime.
- Added `SensorEntity` inheritance for all seven sensor classes; native values were previously not exposed through the sensor entity implementation.
- Corrected health schema identity, IPv6 discovery URL formatting, Core reconnection identity validation and bounded/validated JSON responses.
- Rolled back in-memory pending enrollment on persistent-write failure and reused the existing atomic private JSON store instead of a second persistence implementation.
- Added an explicit `/pairing/recover` operation using fresh administrator-authorized, single-use enrollment secrets. Ordinary duplicate enrollment and authenticated rotation retain their checks. Recovery preserves the old credential until commit and rejects it afterward; failed persistence rolls back the credential change.
- Moved productive TLS handshakes into bounded request workers, added whole-connection deadlines and stricter request framing. An incomplete handshake no longer monopolizes the accept loop.
- Refused Supervisor redirects and environment proxies to prevent token forwarding; bounded its responses. Documented that existing self-info/discovery endpoints need no additional general API or HA-device-control rights.
- Added options/reauth error handling and DE/EN UI text, allowed only intended package files, and strengthened smoke checks to inspect the actual Engine PID 1 UID.
- Added archive SHA-256, tested image ID and platform checks to transfer tested images between build/publish jobs without rebuilding. These workflow checks remain unexecuted.

## Open security and installation gates

1. **Core persistence ordering is unresolved.** The current flow confirms enrollment/recovery at the Engine before creating/updating the HA config entry. A Core crash or durable-save failure afterward can leave an orphan credential or require another administrator recovery. The Engine staging/restart/rollback tests do not prove a distributed transaction. Do not claim interruption-safe Core persistence or alpha readiness. Resolve and test this on the supported Linux HA stack before practical installation.
2. Full HA APIs, coordinator lifecycle, options, reauth UI, sensor values, unload/reload and real discovery delivery remain unverified. Import success alone is not acceptance. There is no assertion here that no critical security issues remain.
3. Docker start/build, privilege dropping, shutdown, volume persistence and app-mode operation require a working daemon and actual container run. Static inspection and Bash parsing do not prove them.
4. No real HA OS/Supervisor or ARM64 hardware/QEMU acceptance occurred. Default-branch workflow availability, registry accessibility and provision of the exact tested image remain installation gates.
5. The full pinned HA dependency environment and its vulnerability audit could not be installed/performed. No global certificate-validation bypass was introduced; private certificates, permanent keys and Supervisor tokens were not added to source/packages. Temporary administrator codes remain intentionally limited to protected Engine startup logs and must not be shared.

## Next reproducible verification

Use `bash scripts/linux_verify.sh` under regular Linux/WSL2 with Python 3.14.2+ and sufficient disk space, then the explicit build/smoke commands in [development.md](development.md). Keep all HA tests enabled. Apply the practical procedure in [installation.md](installation.md) only after the open gates pass; record actual HA OS results in [acceptance-test.md](acceptance-test.md).

This document belongs to the single Phase 2.3 change commit; use `git log -1 --format=%H -- docs/verification-phase-2.3.md` to identify it. The PR description records the resulting full pushed commit ID and remote status. No merge to main, release, container publication or GitHub Actions execution was performed.
