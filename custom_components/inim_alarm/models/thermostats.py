"""Thermostats: the protocol lives in the inim-prime-native library
(inim.prime.native.models.thermostats); this module re-exports it."""
from inim.prime.native.models.thermostats import *  # noqa: F401,F403
from inim.prime.native.models.thermostats import (  # noqa: F401
    KEYPAD_MAX_INDEX,
    MAX_INDEX,
    TEMP_BASE,
    Thermostat as UnifiedThermostat,
    parse_temperatures,
    thermostat_name,
)
