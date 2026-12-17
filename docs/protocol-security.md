# Core–Engine protocol security

## Current observation-only alpha

Core/Engine `0.1.0-alpha.1` use protocol `1.0`. The implemented surface is minimal health, authenticated version/capability polling and administrator-authorized credential lifecycle operations. There are no device-control, automation, resident-learning, model-provider or household-data transfer endpoints. Ordinary HA automations remain independent.

Core always initiates HTTPS with an explicitly verified SHA-256 certificate fingerprint and refuses redirects/plaintext. Engine requires TLS 1.3. Discovery supplies only a location/Engine ID; it never grants certificate trust or changes a stored pin. Reconfiguration must verify the same Engine identity through the administrator's trusted channel. Responses and connection lifetimes are bounded.

## Durable pairing

Core's private, atomically written journal is the source of truth for access credentials; config entries retain metadata/installation identity. HA's ordinary delayed config-entry save is not treated as durable acknowledgement. The journal uses the public `write_utf8_file_atomic(..., private=True)` function on an executor thread, which propagates write failures and synchronizes the file/directory. It does not rely on `Store.async_save` silently logging a failure. Protect the journal and backups: they are private, not encrypted at rest.

Core states are `preparing` with `local_prepared`, `commit_requested`, `committed`, `removing`, and `removed`. Engine transactions are `prepared`, `committed`, or `cancelled`; expired preparations cannot commit. Core generates a random 256-bit key and transaction ID and saves them before any remote prepare. Engine prepare requires a rate-limited five-minute administrator window/code; ordinary enrollment refuses an existing installation. Recovery additionally requires explicit administrator intent; rotation checks the old key too.

`POST /pairing/transaction` accepts prepare/status/commit/cancel with candidate-key proof bound to transaction and installation IDs. See `protocol/transaction.schema.json`. Prepared candidates cannot use `/protocol`. Before commit Core durably records `commit_requested`. Engine uses atomic file replacement plus file/directory fsync before acknowledging a key switch, compares the prior credential revision, and retains committed transaction identity for retry. Engine stores only key hashes. A repeat commit cannot replace a newer credential or resurrect a revoked one.

Only after commit and authenticated protocol/identity validation does Core promote the journal's active key. If the final local save or network response fails, the previously durable candidate remains available for status/commit retry after restart. If HA config-entry creation itself is lost, the user can repeat setup using the same verified Engine and saved journal. An expired/cancelled preparation requires fresh administrator authorization; an old active key remains valid until a replacement is committed. Hardware/storage must honor synchronization; actual power-cut behavior is a live-test item, not inferred from simulated faults.

Existing development credentials migrate without re-pairing. Engine reads formats 1/2 and writes format 3, including transactions and revocation tombstones. Existing authenticated protocol clients remain supported. Old bootstrap endpoints are retained for development-client compatibility but are not used as a fallback by the new Core; use the updated Core for the durable flow. New operations are additive under `durable_pairing_v1`, not device-control authority.

## Revocation and removal

`POST /pairing/revoke` requires the installation's access key. Successful revocation is persisted before acknowledgement, cancels both old and new staged transactions, and is idempotent for a lost response. Core saves removal intent before contacting Engine. Offline removal cannot immediately invalidate a remote credential: the retained journal retries cleanup before subsequent setup. Local storage failure or network failure is reported as incomplete removal, never silently accepted. Keep Engine stopped until cleanup or explicit administrator recovery completes. A completed key replacement rejects the previous key, including after restart.

## Permissions, logs and deployment

Engine has no Home Assistant API credentials, host networking, device mounts, Docker socket or privileged mode. Supervisor supplies its own token only for documented self-info and discovery operations. `/addons/self/info` and discovery registration/removal work without general `hassio_api` access ([official permission reference](https://contributors.home-assistant.io/apps/supervisor-api/)); the token is not forwarded through redirects or environment proxies. Actual Supervisor delivery remains a live test.

App administrator codes are entered through a protected configuration field and never logged. Standalone generated codes are stored in a private file for the five-minute window. Permanent access keys and private certificate material are never emitted in discovery, status entities, diagnostic exports or system logs. The public certificate fingerprint may be logged for trusted comparison. Archives allowlist component source/metadata and exclude local secrets, data and caches.

The same Engine image supports App and standalone deployment. The runtime drops privileges before starting Python; App uses Docker's init and separate minimal permissions. Images need successful manual build/smoke validation on their selected architecture before publication. No HA OS, HACS, physical power-loss or native ARM64 acceptance is claimed by source review or Windows network tests.

Future AI, personal learning and action-policy architectures are outside this alpha and must not be exposed as working features.
