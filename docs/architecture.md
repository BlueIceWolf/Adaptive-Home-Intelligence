# Architecture

## Boundaries

Home Assistant remains the source of truth and the independent execution environment. AHI is a custom integration, not a replacement for HA automations or hardware safety controllers.

The core owns lifecycle, configuration, event filtering, scheduling and storage. Provider adapters implement a common interface with explicit capabilities. Analysis modules use deterministic rules and statistics first. Models are optional tools for interpreting context and proposing structured plans.

## Decision pipeline

Observe authorized entities -> normalize context -> analyze -> propose -> validate policy -> request approval if required -> execute bounded action -> verify result -> record outcome.

All actions pass through one executor. Validate entity scope, action type, parameter limits, freshness, cooldown, conflicts and manual overrides immediately before execution. Reject malformed or unauthorized proposals. No arbitrary service calls or code execution.

## Data

Use local versioned persistence with retention limits, export and deletion. Keep household scopes isolated. Do not equate HA dashboard visibility with an authorization boundary. Do not infer identity from ambiguous presence data. Store provenance and confidence for learned patterns. Do not send history to external models by default.

## Reliability

Use bounded concurrency, event coalescing, timeouts, retries with backoff and cancellation on unload. Offline operation and provider failure must not stop HA. No background work should survive entry unload. No mandatory external database or frontend dependency.
