from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen = True)
class UnifiedLogEvent:
    id: int
    timestamp: datetime
    type: str
    agent: str | None
    location: str | None
    value: str | None


@dataclass(frozen = True)
class LogPage:
    """A stretch of the log, newest first, going back in time."""
    events: list[UnifiedLogEvent]
    next_offset: int | None      # None: the log ends here
    capacity: int | None = None  # how many events the panel keeps, when it says so
