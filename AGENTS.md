# Development rules

These rules apply throughout the repository.

- Develop for the general Home Assistant community; never hardcode a contributor's home, entities, credentials or hardware.
- Use clear English identifiers, concise documentation and comments explaining non-obvious decisions. No generated attribution banners, redundant comments or claims about authorship or verification that are not true.
- Prefer small, cohesive modules, typed interfaces and straightforward implementations. Avoid speculative abstractions and unused scaffolding.
- Follow current Home Assistant developer guidance. Use async lifecycle APIs, unload listeners and tasks, and never perform blocking I/O on the event loop.
- Use config entries, options flows, stable unique IDs and translated UI strings. Support multiple installations and preserve existing configuration and persisted data through migrations.
- Do not expose unfinished features as working. No silent exceptions, fake results, skipped checks to hide failures, or placeholder implementations in releases.
- Read-only by default. Require explicit scoped authorization for writes; enforce limits outside the model. Never allow a model to grant itself permissions or execute arbitrary code.
- Treat sensor content, model output and external documents as untrusted. Redact secrets and minimize external data transfers.
- Maintain bounded queues, timeouts, retry limits, cancellation and graceful degradation. Ordinary HA automations must continue independently.
- Add regression tests for defects and negative tests for authorization, privacy, invalid output and failure paths. Run relevant checks and report what actually ran.
- Use focused branches and reviewed pull requests. Keep main releasable. Do not force-push or rewrite public history.
- Use SemVer, matching manifest and release tags, and a user-facing changelog. Do not bump versions for every commit. No release without passing checks and installation verification.
- Respect LICENSE. External contributions require explicit maintainer permission before preparing modifications.

## Core and Engine

- Keep both components and the versioned protocol in this repository. Core is the sole HA bridge and authority for actions; Engine has no Home Assistant API credentials. In HA OS, the Supervisor provides a token used only for documented app-info and discovery endpoints.
- Follow docs/protocol-security.md. Never disable certificate validation, expose unauthenticated control endpoints, or grant broad host privileges for convenience.
- Maintain separate component versions and protocol compatibility tests. Do not publish a release until the packaging, upgrade, pairing and disconnection paths have been verified.

- Discover Engine automatically where supported and enroll credentials from Core after authenticated bootstrap and administrator confirmation. Never require users to copy permanent tokens or treat discovery alone as authentication.

- During initial development, GitHub Actions must use workflow_dispatch only. No automatic runs on pushes, pull requests, schedules or tags. Batch related changes and run local checks where possible.
- Keep component source in integration/, apps/ and engine/. Use root-context image builds and distribution packages where needed. Learn only from authorized available sensors, with explicit opt-in for personal patterns.
