"""Constants for the irlingo integration."""

from typing import Final

DOMAIN: Final = "irlingo"

CONF_REMOTE: Final = "remote"
CONF_MANUFACTURER: Final = "manufacturer"
CONF_DEVICE_TYPE: Final = "device_type"
CONF_INFRARED_EMITTER_ENTITY_ID: Final = "infrared_emitter_entity_id"
CONF_INFRARED_RECEIVER_ENTITY_ID: Final = "infrared_receiver_entity_id"
CONF_MODEL: Final = "model"
CONF_DUTY_CYCLE: Final = "duty_cycle"
CONF_FREQUENCY: Final = "frequency"
CONF_KEY: Final = "key"

# Where a recorded remote is shared, so the next release has it for everyone
SHARE_URL: Final = "https://github.com/mortenmathiasen/irlingo/issues/new?template=recorded_remote.yml"

# The types of device a remote can control (its "types"), in the order offered;
# remotes without types are "other"
DEVICE_TYPES: Final = [
    "climate",
    "tv",
    "settopbox",
    "player",
    "audio",
    "projector",
    "computer",
    "fan",
    "light",
    "other",
]

# Carrier frequency for remotes that give none, as LIRC assumes
DEFAULT_FREQUENCY: Final = 38000

# Home Assistant HVAC modes for a remote's mode values (as the ESPHome component guesses them)
MODE_GUESSES: Final = {
    "AUTO": "heat_cool",
    "HEAT": "heat",
    "COOL": "cool",
    "DRY": "dry",
    "FAN": "fan_only",
    "FAN_ONLY": "fan_only",
    "OFF": "off",
}
