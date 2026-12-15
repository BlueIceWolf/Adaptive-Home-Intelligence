# Security policy

No version has been released yet.

Report vulnerabilities privately using GitHub private vulnerability reporting if enabled; otherwise request a private reporting channel from the maintainer without disclosing exploit details publicly.

Never include access tokens, private URLs, household histories or identifying information in public reports.

AHI must default to observation, use explicit entity and action allowlists, and validate every proposed action outside the language model. Locks, alarm systems and equipment safety controls must not be autonomously operated. Cloud processing is opt-in. Security failures must fail closed for actions while leaving ordinary Home Assistant functions unaffected.

## Component communication

The mandatory trust boundary, TLS, pairing, token lifecycle, isolation and protocol release gates are specified in [protocol security](docs/protocol-security.md). Engine must never receive HA credentials or directly invoke HA services. Core remains the only authorization and execution authority.
