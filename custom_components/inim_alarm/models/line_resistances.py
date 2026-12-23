"""Zone line resistances: the protocol and the line-state rules live in the
inim-prime-native library (inim.prime.native.models.line_resistances); this
module re-exports them and keeps the Home Assistant-only settings."""
from typing import Final

from inim.prime.native.models import line_resistances as _native
from inim.prime.native.models.line_resistances import *  # noqa: F401,F403
from inim.prime.native.models.line_resistances import (  # noqa: F401
    LINE_RECORD_SIZE,
    LINE_SETTINGS_ADDRESS,
    OPEN_LINE_OHM,
    BalanceType,
    LineSetting,
    LineState,
)

LINE_RESISTANCES_SCAN_INTERVAL_MIN: Final[int] = 5000   # ms; 0 = disabled


class TerminalLine(_native.TerminalLine):
    """The library's, with Prime/STUDIO's and SmartLeague's rule for a normally
    closed line with a shutter or inertial detector: always at rest (the
    alarm is counted from its pulses), whatever the resistance."""

    @property
    def states(self):
        if self.ohm is not None and self.setting.balance == BalanceType.NORMALLY_CLOSED and self.setting.pulse_detector:
            return LineState.STANDBY, None
        return super().states
