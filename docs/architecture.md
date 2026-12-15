# Architecture

AHI is a monorepo with a native Home Assistant integration (Core) and a separate Engine distributed as a Home Assistant app or standalone container. Core is the only bridge between Home Assistant and Engine. Normal HA automations and equipment safety controllers remain independent.

## Repository layout

- integration/custom_components/adaptive_home_intelligence/: Core config flows, connection coordinator, status entities and redacted diagnostics.
- apps/ahi_engine/: Supervisor app packaging, configuration and container build.
- engine/: HTTPS service, persistent identity, staged pairing, credential storage, health and discovery.
- protocol/: versioned wire schemas and compatibility fixtures.
- tests/: Engine unit tests, package checks and Home Assistant/Core-over-HTTPS tests.

The app and standalone container use the same Engine implementation. No duplicated business logic. AI providers, household learning and autonomous action features are not implemented in this alpha. No mandatory external database is used.

## Trust boundary

Engine has no Home Assistant API token, direct HA WebSocket access, Docker socket or access to HA configuration. It uses the Supervisor token only for the documented app-info and discovery endpoints; it cannot call HA services directly. Core initiates authenticated connections to Engine; no inbound HA callback endpoint is required. Engine returns proposals, never commands that bypass policy. See [protocol security](protocol-security.md).

## First-run setup

Core discovers the local Engine app, then requires the administrator to confirm the Engine's SHA-256 certificate fingerprint and short-lived pairing code before enrollment. Discovery is not an identity proof. Core generates and enrolls the permanent credential automatically; it is never manually copied.

## Future decision pipeline

If implemented in a later phase, Core will select authorized entities and minimize context -> Engine analyzes and proposes -> Core independently validates policy -> approval if required -> Core executes a narrowly typed action -> verifies outcome -> returns scoped feedback.

Validate entity scope, action type, parameter limits, freshness, cooldown, conflicts and manual overrides immediately before execution. Use deny-by-default allowlists, not arbitrary service names or templates. No autonomous locks, alarms or equipment safety controls. No model can modify permissions. Treat all model output and external content as untrusted.

## Future data and reliability

Future Engine learning storage, retention, export and deletion must be local and versioned. Core will own authorization and action audit records. Keep household scopes isolated and do not infer identity from ambiguous presence data. HA dashboard visibility is not an authorization boundary.

Use bounded concurrency, event coalescing, timeouts, retry limits, cancellation on unload and backoff. On disconnection or incompatible protocol, Core rejects pending actions and normal HA continues. Engine restart must not replay old commands. No stale proposals are executed after reconnect.

## Releases

Core and Engine use independent SemVer versions; wire protocol has its own major/minor version. Use component-specific tags (core/vX.Y.Z, engine/vX.Y.Z) and a tested compatibility matrix. Before enabling HACS releases, verify its tag selection behavior; if needed use a coordinated repository release with separate component versions in metadata. No release without actual install and upgrade checks.

See [development and verification](development.md) for build layout, manual CI and dynamic learning requirements.
