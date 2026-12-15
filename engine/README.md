# Engine

The Engine is a local HTTPS service with a versioned health/protocol response, persistent identity and certificate, staged enrollment, credential rotation and bounded Supervisor/Zeroconf discovery. It does not have Home Assistant API access, model providers or device-control code. The Supervisor token is used only for the documented app-info and discovery endpoints in HA OS app mode.
