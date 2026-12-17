# Home Assistant OS acceptance checklist

Run this checklist only on a disposable test Home Assistant OS installation after the branch and its matching container image are available. Use the branch-specific repository URL in [installation.md](installation.md). Public image retrieval is currently blocked (`denied`), and none of these steps are marked as passed. See [the current verification record](alpha-readiness.md) before beginning.

Record the HA OS/Core version, app image digest, Core/Engine/protocol versions, date, and evidence (redacted logs/screenshots) for every row. Do not include pairing codes, permanent keys, Supervisor tokens, or private-key contents in the evidence.

| Check | Expected result | Evidence to record | Status |
|---|---|---|---|
| Add the AHI app repository | Repository is accepted and the app listing matches the tested branch/image | Repository URL and HA OS version | Not run |
| Install Engine | App pulls the intended image and reaches a healthy running state | Image digest and app status | Not run |
| Start Engine | Engine creates persistent identity and TLS certificate; service runs unprivileged | Startup status and redacted logs | Not run |
| Install Core integration | Integration loads on the supported HA Core version | Integration setup log | Not run |
| Automatic discovery | Supervisor and/or Zeroconf offers the running Engine without trusting the advertisement | Config-flow discovery result | Not run |
| Secure first pairing | Administrator confirms the Engine fingerprint and short-lived code; invalid fingerprint is rejected | Flow result and negative-case result | Not run |
| Automatic key generation | Core generates a 256-bit key, completes staged enrollment, and does not display or log it | Successful setup and redacted logs | Not run |
| Status entities | Expected Engine status entities appear with no credential attributes | Entity list and sanitized attributes | Not run |
| Diagnostics export | Diagnostics omit access keys, pairing codes, Supervisor tokens, and private material | Sanitized export review | Not run |
| Engine restart | Engine ID, certificate, and enrolled connection persist; no re-pairing is requested | Before/after IDs and connection status | Not run |
| Home Assistant restart | Config entry loads and reconnects using the existing key | Startup log and status | Not run |
| Network interruption | Core reports unavailable and recovers after connectivity returns | Timeline and status | Not run |
| Invalid access key | Engine rejects the request and Core does not report a healthy authenticated connection | Negative request result | Not run |
| Certificate change | Core refuses the changed certificate until an administrator explicitly re-verifies it | Changed-certificate negative result | Not run |
| Key rotation | Rotation is staged, verified, persisted, and the old key is rejected | Old/new authentication results | Not run |
| Reauthorized pairing | A new explicit pairing can restore a revoked/lost credential without silently replacing another Engine | Flow result and negative duplicate result | Not run |
| Deinstall integration/app | Unload and removal complete without affecting ordinary HA automations | HA logs and automation check | Not run |
| Back up data | Backup contains needed app data and is handled as sensitive | Backup manifest (no secret values) | Not run |
| Restore data | Restored Engine ID/certificate/credentials operate as expected or explicitly require re-pairing | Restore log and connection result | Not run |

Any failed, skipped, or environment-blocked item remains open. Do not mark the app installable or release-ready until the relevant installation, upgrade, pairing, restart, and recovery paths pass.

## Persistence and interruption gate

The current durable journal/transaction implementation and its injected-failure HTTPS regressions are described in [current readiness](alpha-readiness.md). The earlier confirmation-before-save defect is no longer the implemented flow. On the actual HA installation, additionally interrupt setup after Engine commit and before the final Core acknowledgement; restart both sides and resume without losing the candidate key. Record actual storage/power-cut behavior separately from automated fault injection. No rows above are marked passed by these code changes.
