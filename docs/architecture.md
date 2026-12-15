# Architecture

AHI is a monorepo with a native Home Assistant integration (Core) and a separate Engine distributed as a Home Assistant app or standalone container. Core is the only bridge between Home Assistant and Engine. Normal HA automations and equipment safety controllers remain independent.

## Repository layout

- integration/custom_components/adaptive_home_intelligence/: Core, config flows, entity discovery, scoped context, policy, approvals, execution and diagnostics.
- apps/ahi_engine/: Supervisor app packaging, configuration and container build.
- engine/: standalone service, provider adapters, scheduling, statistics, memory and specialist agents.
- protocol/: versioned wire schemas and compatibility fixtures.
- tests/: integration, engine, protocol and security tests.

The app and standalone container use the same Engine implementation. No duplicated business logic. Core is usable for setup, status and observation without Engine; intelligent processing requires Engine. No mandatory external database.

## Trust boundary

Engine has no Home Assistant token, Supervisor API access, direct HA WebSocket access, Docker socket or access to HA configuration. It cannot call HA services directly. Core initiates authenticated connections to Engine; no inbound HA callback endpoint is required. Engine returns proposals, never commands that bypass policy. See [protocol security](protocol-security.md).

## First-run setup

Core discovers the local Engine app, verifies its identity through an authenticated bootstrap, generates a unique credential and enrolls it automatically. The administrator confirms the intended instance; manual entry of the permanent credential is not required. Use the secure fallback described in the protocol security document if automatic bootstrap cannot be verified.

## Decision pipeline

Core selects authorized entities and minimizes context -> Engine analyzes and proposes -> Core independently validates policy -> approval if required -> Core executes a narrowly typed action -> verifies outcome -> returns scoped feedback.

Validate entity scope, action type, parameter limits, freshness, cooldown, conflicts and manual overrides immediately before execution. Use deny-by-default allowlists, not arbitrary service names or templates. No autonomous locks, alarms or equipment safety controls. No model can modify permissions. Treat all model output and external content as untrusted.

## Data and reliability

Engine owns local versioned learning storage, retention, export and deletion. Core owns authorization and action audit records. Keep household scopes isolated and do not infer identity from ambiguous presence data. HA dashboard visibility is not an authorization boundary.

Use bounded concurrency, event coalescing, timeouts, retry limits, cancellation on unload and backoff. On disconnection or incompatible protocol, Core rejects pending actions and normal HA continues. Engine restart must not replay old commands. No stale proposals are executed after reconnect.

## Releases

Core and Engine use independent SemVer versions; wire protocol has its own major/minor version. Use component-specific tags (core/vX.Y.Z, engine/vX.Y.Z) and a tested compatibility matrix. Before enabling HACS releases, verify its tag selection behavior; if needed use a coordinated repository release with separate component versions in metadata. No release without actual install and upgrade checks.

See [development and verification](development.md) for build layout, manual CI and dynamic learning requirements.
