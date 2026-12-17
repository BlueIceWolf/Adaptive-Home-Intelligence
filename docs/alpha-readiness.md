# Alpha readiness â€“ durable pairing and owner live test

Date: 2026-12-17. Core/Engine `0.1.0-alpha.1`, protocol `1.0`. Historical local verification record before the first hosted Linux build. The current hosted build/publication results are recorded in PR #1 and the v0.1.0-alpha.1 prerelease; practical HA acceptance remains pending.

## Implemented and reviewed

The known Core-save ordering defect is addressed by a private atomic journal rather than HA's delayed config-entry persistence. Core durably stores candidate credentials and transaction identity before remote prepare/commit. Engine records prepared/committed/cancelled states, compares the prior credential revision, commits with file/directory synchronization, and handles retries using the same candidate-key proof. Failed final Core saves or lost responses retain the already durable key. Lost config-entry creation can be resumed from the journal through setup. Existing development keys migrate into that journal; metadata-only entries avoid a second permanent-key copy.

Rotation retains the prior key until commit and rejects it afterward. Recovery requires fresh administrator authorization and can retain the existing installation ID when the local journal is lost. Revocation is persistent/idempotent and cancels legacy as well as new pending transactions. Removal first records intent, then proves all held keys revoked/invalid; offline cleanup remains pending and is retried before subsequent setup. Local storage failure or unreachable Engine is not described as successful remote unpairing.

TLS pins, HTTPS-only URLs, identity/protocol validation, redirect refusal, size limits and request deadlines remain enforced, including for resumed transactions. System logs no longer contain administrator codes. App uses a protected code field; standalone generated codes are read from a private file. No model integration, resident collection, device control, automation change or external household-data transfer was added.

## Actual environment and evidence

The repository was initially clean at `e8ae598f65826b4ce6eb894eebf647e6b302fe88`, matching remote `foundation/manual-verification`. PR #1 remained an open draft and main was unchanged. C: had no free space, so the owner-authorized checkout/available project venv were placed under `D:\AHI-Development`. No Linux distribution or full local HA environment was installed for this phase.

Actual host: Windows 11 build 26300 AMD64, PowerShell, CPython 3.13.12 in the project venv. Home Assistant was not installed or executed. The full workflow test target remains HA 2026.10.4 with Python 3.14.2+ on Linux. Tests below were repeated on the final source; earlier phase results are not used as current evidence.

| Check | Actual result |
|---|---|
| Executable test subset | **58 passed, 10 subtests passed, 0 failed** |
| Durable Core/Engine HTTPS regressions | **15 passed** using the production `PairingClient`, `EngineServer`, TLS certificates and disk-backed stores |
| Other TLS tests | **5 passed**, including real TLS 1.3 rotation/restart, untrusted certificate rejection, incomplete-handshake isolation and the actual container healthcheck client |
| Python syntax / Ruff | Passed |
| Protocol / JSON / YAML | Draft 2020-12 schemas validated; **11 JSON and 5 YAML** files parsed; exactly two manual-only workflows |
| Dependency consistency | `pip check` passed for the available project venv; not a full HA dependency audit |
| Package checks | Both manual and HACS layouts complete/allowlisted and reproducible; canonical/root manifest metadata and component version consistency checked |
| Docker configuration | `docker compose config --quiet` passed; entrypoint/smoke Bash syntax checked; architecture/init/permissions reviewed against official interfaces |
| Docker build/smoke | Not run: daemon probe fails because `dockerDesktopLinuxEngine` pipe is missing; no locally tested image claimed |
| Full `python scripts/verify.py` | Compilation/Ruff passed; pytest stops with **one collection error**, `ModuleNotFoundError: homeassistant` |
| HA tests | **5 not executable here**; retained unchanged in scope, with assertions updated for journal-backed credentials |
| HA UI / App / HACS / ARM64 | Not live-tested; owner checklist required |

Subset command: `python -m pytest -q tests --ignore=tests/test_config_flow_e2e.py`. The complete verifier was also run without exclusions and its failure is reported separately. Initial package-content expectations were updated to require the newly shipped credential modules; no failing tests were suppressed. Injected write/response failures are negative tests wrapping real network/disk operations, not synthetic end-to-end success responses.

The durable tests cover initial local-save failure before any prepare, lost prepare/commit responses, both-component restart, failed final local save, Engine commit-save rollback, interrupted rotation, expired preparation, idempotent commit, wrong key/installation proof, revoked/lost-key recovery, malformed/unauthorized requests, HTTP/wrong pin, replay after revocation, offline removal and lost removal responses during rotation. The filesystem callbacks in these Windows tests use the production Engine JSON store; the HA executor/`write_utf8_file_atomic` adapter itself is source-reviewed/compiled, not executed on HA here. Physical power cuts/storage-controller behavior are not inferred from fault injection.

## Installable artifacts prepared

- Manual: `dist/adaptive_home_intelligence-0.1.0-alpha.1.zip`
  SHA-256 `234838fcc70d78ed48972cba1a303e929a6990813d0ec4a8ca7f0aca130c1727`.
- HACS: `dist/adaptive_home_intelligence-hacs.zip`
  SHA-256 `bae4869a840a0b192e65590daaf020d66bc7166f6978d83d2504fe1d790851a2`.

Both were built twice from unchanged source with matching full-byte checks. Text line endings, timestamps, order and permissions are deterministic. The manual archive preserves `custom_components/adaptive_home_intelligence/`; the HACS archive is flat. Both include the unchanged license and translations and exclude private data, keys, caches, local configuration and test environments. Actual release/HACS delivery is still unverified.

The two existing workflows retain `workflow_dispatch` only and false defaults for publication/ARM64. Build now uploads tested image archives even without publication, with SHA-256 and image identity metadata. Publication still requires explicit selection and uses the exact tested saved images, never a publish-job rebuild. App metadata supports automatic start, minimal permissions and explicit AMD64/AArch64 image labels. Container smoke also checks labels, actual UID, certificate/identity persistence and trusted HTTPS health. None of those workflow/container runtime checks are claimed as already executed.

## Remaining gates and risks

- Owner must approve and run the existing manual Build, retain full Linux/HA results and smoke-test both intended architectures before publication. No successful hosted CI is claimed.
- Actual HA config/reconfigure/options flows, discovery delivery, entity lifecycle, removal notifications/logs, HA atomic file API execution, HACS release extraction and HA OS App runtime remain owner acceptance items. Import/compilation is not acceptance.
- Offline removal cannot instantly revoke an unreachable remote key. Keep Engine stopped until journaled cleanup or explicit administrator recovery completes; do not delete the journal to hide a failure. Protect matched backups of HA `.storage` and Engine `/data`.
- Actual sudden power loss and native ARM64 hardware behavior remain unverified. Filesystem synchronization must be honored by the underlying storage. Full dependency vulnerability auditing was not performed on the unavailable HA environment.
- New durable pairing/removal requires the updated Engine; there is no silent fallback to the old non-durable bootstrap. Existing authenticated version/status polling stays compatible under protocol 1.0. Storage-format downgrades require a matching backup.
- No remaining critical defect was identified in the targeted implemented pairing path after these regressions; this is not a claim of completed production/HA OS security acceptance.

Follow [release preparation](release-preparation.md), [installation](installation.md) and [the compact live checklist](live-test.md). Merge to main, workflow execution, tags/releases and registry publication all remain owner approval steps. This record belongs to the single change commit; the updated PR description records its full pushed SHA. [The previous Phase 2.3 record](verification-phase-2.3.md) remains historical evidence and does not describe the current resolved persistence defect.
