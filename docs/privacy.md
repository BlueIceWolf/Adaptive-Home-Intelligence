# Privacy

Local processing is the default. No telemetry or mandatory account. External providers require explicit configuration and disclosure of what data is sent. Users must be able to select permitted entities, retention periods and household scopes, inspect and delete learned data, and disable processing. Secrets must be excluded from diagnostics and logs. These are design requirements, not claims about an implemented release.

Core filters household context before transmission to Engine. Each installation and household scope is isolated. Engine receives no HA access token. External provider transfers require separate opt-in. Pairing secrets and credentials must never be included in diagnostics, model prompts or exports.
