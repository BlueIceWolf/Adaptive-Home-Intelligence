# Core–Engine protocol security

Status: normative design, not an implemented security guarantee.

## Alpha implementation

The Engine exposes only HTTP JSON handlers over TLS, with pairing disabled by default. Pairing requests require the explicit app pairing option or `AHI_PAIRING_ENABLED=true`. When enabled without a supplied standalone code, the Engine generates a random administrator code and prints it with the certificate fingerprint to the administrator-only app/container logs; both the pairing window and one-time code expire within five minutes. Treat the temporary code as a secret and do not share logs. Pairing codes can open at most eight transactions. Enrollment is staged: the code is consumed into a five-minute transaction, then confirmed by a second authenticated request. The Engine stores only SHA-256 hashes of permanent 256-bit keys.

## Network and identity

Core initiates outbound HTTPS requests to Engine. Engine exposes only its dedicated API on a private app network or explicitly configured private interface. No public ingress, automatic port forwarding, plaintext fallback or direct HA access. Remote installations use the same protocol; a VPN is optional defense in depth, not a substitute for authentication.

Use TLS 1.3 with authenticated server certificates. For local self-signed deployments, verify the SHA-256 certificate fingerprint through a trusted installation channel before accepting it; never silently trust a certificate on first network contact. Certificate changes require explicit re-verification unless authorized by an already trusted certificate chain. Use standard TLS libraries, not custom cryptography.

## Discovery and first-run pairing

Core automatically discovers the installed AHI Engine app on HA OS using the documented Supervisor discovery endpoint; Engine reads the app hostname from `/addons/self/info` and registers only after its local HTTPS health check succeeds. The app receives the Supervisor token but uses it only for app-info/discovery registration and cleanup. These endpoints are available without `hassio_api: true`, so the app does not request that broader API permission ([Supervisor API reference](https://contributors.home-assistant.io/apps/supervisor-api/)). Validate the expected app identity and repository origin where available. Discovery is a location hint, not proof of identity. Never trust arbitrary network advertisements or select an ambiguous candidate silently. For standalone installations, offer endpoint entry and optional local discovery.

The administrator selects the discovered instance and confirms pairing once in Home Assistant using the fingerprint and short-lived code shown in administrator-only Engine logs. Do not assume discovery metadata is confidential or authenticated. The code only authorizes a request for a separate, single-use enrollment secret; Core then verifies the pinned certificate, generates a permanent key and completes staged enrollment. Never silently downgrade TLS or trust on first use.

After verifying TLS 1.3 and the Engine identity, Core generates a unique 256-bit credential using the operating system CSPRNG. Core enrolls that credential over the authenticated, encrypted bootstrap session. Engine atomically consumes the enrollment secret and stores only a cryptographic digest associated with the Core installation ID and permitted protocol operations. Core stores the credential in restricted HA config-entry storage after successful verification. Neither user nor administrator needs to manually copy the permanent credential into either component. The enrollment secret must have at least 128 bits of randomness, expire within five minutes and be rate-limited.

Use staged enrollment and rotation transactions with bounded expiry and idempotent retry to recover from interruption between Engine state changes and Core persistence. Verify authentication and protocol compatibility before marking setup complete. A failed enrollment or rotation must not leave an indefinitely valid orphan credential. Existing pairings must not be overwritten by discovery or restart. Reconnect automatically using persisted credentials; re-enrollment and rotation require explicit administrator approval. Support revocation and explicit reset on both sides. Never expose permanent access credentials in URLs, discovery advertisements, entity attributes, model prompts, logs or diagnostic exports. The temporary code is shown only in administrator-only startup logs during its five-minute pairing window. Protect backups; do not claim HA config storage is encrypted at rest.

## Protocol

Versioned JSON over HTTPS, strict schemas, bounded message sizes, response deadlines and rate limits. Authenticate every endpoint except minimal health and explicitly enabled pairing. Health exposes no sensitive metadata. Negotiate protocol major/minor and capabilities before exchanging household data. Reject incompatible major versions and unsupported capabilities.

Core submits only explicitly permitted snapshots and events, with scoped identifiers. Engine returns structured proposals through authenticated polling; there are no unsolicited HA callbacks. Proposal fields include installation ID, scope, unique ID, context revision, action type, target, typed parameters and expiry. Core enforces maximum age, rejects replay and duplicates using persistent identifiers, and invalidates outstanding proposals after restart, disconnect, permission changes or manual override. Never trust a model-supplied identity, timestamp, authorization or safety assessment.

## Isolation

Engine app runs without privileged mode, host networking, host PID namespace, Docker socket, HA config mounts or HA API access. Its narrowly scoped Supervisor API access is used only to register and remove discovery metadata, not to control Home Assistant or other apps. Run as a non-root service where supported; minimize capabilities, writable paths and resource usage. Do not mount other apps' data. Only the Core knows how to execute HA actions. Engine credentials must not grant access to HA itself. Cloud providers receive only explicitly approved minimized context.

## Release gates

Test discovery spoofing, ambiguous instances, unauthorized bootstrap, interrupted enrollment, orphan credential expiry, restart without re-pairing, invalid certificates, expired and reused pairing secrets, invalid and revoked tokens, cross-installation access, malformed or oversized payloads, incompatible versions, replay across restarts, stale context, unauthorized targets, concurrent duplicate proposals, manual overrides, provider failure and disconnection. Verify actual HA OS app installation and standalone container operation. No autonomous release until the policy and action path pass negative tests.
