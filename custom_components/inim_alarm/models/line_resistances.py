"""Zone line resistances: the protocol and the line-state rules live in the
inim-prime-native library (inim.prime.native.models.line_resistances); this
module re-exports them and keeps the Home Assistant-only settings."""
from typing import Final

from inim.prime.native.models.line_resistances import *  # noqa: F401,F403
from inim.prime.native.models.line_resistances import (  # noqa: F401
    LINE_RECORD_SIZE,
    LINE_SETTINGS_ADDRESS,
    OPEN_LINE_OHM,
    BalanceType,
    LineSetting,
    LineState,
    TerminalLine,
)

LINE_RESISTANCES_SCAN_INTERVAL_MIN: Final[int] = 5000   # ms; 0 = disabled
