# Changelog

## Core 0.1.0-alpha.4

- Suggest roles for manual confirmation and flag missing coverage, outages, unusual power changes and potential double counting in the admin-only AHI Energy panel.
- Compare two complete local days of Home Assistant statistics on explicit request per approved meter. No additional history storage, Engine change or new pairing.

## Unreleased

- Establish project architecture, development rules, security and privacy requirements.
- Define source-available licensing and the initial release roadmap.

- Define the hybrid Core/Engine monorepo and authenticated protocol security requirements.

- Specify automatic Engine discovery and Core-generated credential enrollment with authenticated bootstrap and recovery.

- Establish component directories, initial health contract and manual-only verification workflow.
- Implement the shared Engine HTTPS service, persistent credential hashes, pairing lifecycle, Docker packaging and the native Core foundation.
- Harden pairing to opt-in, add staged enrollment and key rotation, enforce HTTPS URL validation, persist Engine identity and certificates, and add secure status entities.
- Correct Supervisor discovery ordering and response parsing, align the Engine image entrypoint, and prepare deterministic integration packaging and local verification.

- Correct the Linux test Python version, sensor entity inheritance, health schema and IPv6 discovery URLs.
- Bound client responses and connection lifetimes, prevent Supervisor token forwarding through redirects, and roll back failed enrollment persistence.
- Add explicit administrator-authorized credential recovery, package allowlisting, tested-image transfer checks and regression coverage.

- Persist resumable Core/Engine pairing transactions before credential activation; recover lost responses and failed final saves without losing the candidate key.
- Make rotation/revocation idempotent across restarts, cancel superseded/legacy preparations on unpairing, and migrate development credentials into a private Core journal.
- Prepare HACS release and manual ZIP assets, independent component updates, explicit App architecture labels/healthchecks/autostart, and secret-free system logs.
- Provide tested-image artifacts without publication and a compact owner-operated live acceptance checklist.

## Core 0.1.0-alpha.3 – guided energy sensor selection

- Add an explicitly authorized metadata search with power/energy suggestions explained by device class and unit; no names-based guesses about whole-home or PV scope.
- Add user-confirmed source meanings (household, grid import/export/exchange, PV, individual device or unassigned), without guessing from entity names.
- Add an on-demand local reading preview with units, last HA report timestamp and per-source next steps; never sum overlapping meters or store preview readings in options/status/diagnostics.
- Require a separate confirmation before storing up to 16 selected sources, with no preselected candidates; keep the prior selection until replacement or explicit revocation.
- Monitor only approved sources locally and expose counts for valid, missing, unavailable, changed or invalid readings without exporting household values or names.
- Preserve source scopes across connection changes; remove listeners and pending refreshes on reload/unload. Add German/English UI and regression coverage.
- Core remains compatible with Engine 0.1.0-alpha.2 and protocol 1.0. No Engine update, household data transfer, AI or device control is introduced.

## 0.1.0-alpha.2 – App startup hotfix

- Fix App startup when Supervisor creates root-owned private options.json; grant only the Engine group read access before dropping privileges.
- Exercise private Supervisor options, App restarts and symlink rejection in both architecture smoke tests.
- Keep the Engine unprivileged and protocol 1.0 compatible; no changes to pairing or stored identity.

## 0.1.0-alpha.1 – experimental prerelease

- HTTPS-only status observation, persistent Engine identity/TLS certificate and Core-generated access credentials.
- Durable resumable pairing, rotation, administrator recovery and authenticated unpairing.
- App and standalone multiarch container, HACS release ZIP and manual integration ZIP.
- English/German installation instructions; no AI provider, resident learning or device/automation control.

Practical HA OS/HACS and hardware acceptance is still required; this alpha is not production-ready.
