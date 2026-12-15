# Development and verification

All GitHub Actions workflows are manually dispatched during initial development. No push, pull request, schedule, tag or chained workflow triggers. Use a single verification workflow initially; add manual packaging and publishing only when the installable components are ready. Cancel redundant runs and avoid publishing development images automatically.

The monorepo contains integration/, apps/, engine/, protocol/ and tests/. Distribution packages may have a different layout to meet Home Assistant requirements. Use a root build context for the Engine container and publish the same tested image for the app and standalone deployment.

The initial development increment establishes a read-only health endpoint and a version contract. It is not a deployable app or a paired integration. The next increment must implement authenticated bootstrap and verify actual Supervisor discovery on HA OS before exposing household data.

Use available, authorized devices dynamically. Track device and entity registry changes, sensor quality, availability and provenance. New sensors can improve capabilities after authorization. Do not equate room occupancy with an identified resident. Personal learning is opt-in and must support deletion and correction.

## Alpha installation status

The Engine is startable as a standalone HTTPS service or container. Pairing is disabled unless `AHI_PAIRING_ENABLED=true` or the app's `pairing_enabled` option is enabled. The same option must be disabled after enrollment. Certificate fingerprints must be explicitly supplied by the administrator.

The HA OS app packaging structure is present, but native app repository discovery and HA OS installation have not been verified in this environment. Docker Desktop is unavailable in this environment, so container start and TLS tests could not be executed locally.
