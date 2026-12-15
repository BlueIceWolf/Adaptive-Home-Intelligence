# Core–Engine protocol security

Status: normative design, not an implemented security guarantee.

## Network and identity

Core initiates outbound HTTPS requests to Engine. Engine exposes only its dedicated API on a private app network or explicitly configured private interface. No public ingress, automatic port forwarding, plaintext fallback or direct HA access. Remote installations use the same protocol; a VPN is optional defense in depth, not a substitute for authentication.

Use TLS 1.3 with authenticated server certificates. For local self-signed deployments, verify the SHA-256 certificate fingerprint through a trusted installation channel before accepting it; never silently trust a certificate on first network contact. Certificate changes require explicit re-verification unless authorized by an already trusted certificate chain. Use standard TLS libraries, not custom cryptography.

## Pairing and credentials

An administrator explicitly starts pairing from the Engine's trusted local administration interface and enters the one-time pairing secret in the HA config flow. Generate at least 128 bits of randomness, expire within five minutes, rate-limit attempts, and atomically consume on success. Pairing is disabled by default and requires verified TLS before transmitting the secret.

Issue a separate cryptographically random 256-bit bearer credential per Core installation, scoped to protocol operations and associated with a unique installation ID. Store only a cryptographic digest on Engine; compare in constant time. Core stores the token in restricted HA config-entry storage, never in entity attributes, URLs, logs or diagnostic exports. Protect backups; do not claim HA config storage is encrypted at rest. Support explicit revocation, re-pairing and rotation. No shared default credentials.

## Protocol

Versioned JSON over HTTPS, strict schemas, bounded message sizes, response deadlines and rate limits. Authenticate every endpoint except minimal health and explicitly enabled pairing. Health exposes no sensitive metadata. Negotiate protocol major/minor and capabilities before exchanging household data. Reject incompatible major versions and unsupported capabilities.

Core submits only explicitly permitted snapshots and events, with scoped identifiers. Engine returns structured proposals through authenticated polling; there are no unsolicited HA callbacks. Proposal fields include installation ID, scope, unique ID, context revision, action type, target, typed parameters and expiry. Core enforces maximum age, rejects replay and duplicates using persistent identifiers, and invalidates outstanding proposals after restart, disconnect, permission changes or manual override. Never trust a model-supplied identity, timestamp, authorization or safety assessment.

## Isolation

Engine app runs without privileged mode, host networking, host PID namespace, Docker socket, HA config mounts, Supervisor API or HA API access. Run as a non-root service where supported; minimize capabilities, writable paths and resource usage. Do not mount other apps' data. Only the Core knows how to execute HA actions. Engine credentials must not grant access to HA itself. Cloud providers receive only explicitly approved minimized context.

## Release gates

Test invalid certificates, expired and reused pairing secrets, invalid and revoked tokens, cross-installation access, malformed or oversized payloads, incompatible versions, replay across restarts, stale context, unauthorized targets, concurrent duplicate proposals, manual overrides, provider failure and disconnection. Verify actual HA OS app installation and standalone container operation. No autonomous release until the policy and action path pass negative tests.
