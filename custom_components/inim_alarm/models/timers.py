from dataclasses import dataclass


@dataclass(frozen=True)
class UnifiedTimer:
    timer_id: int
    label: str
    active: bool
    enabled: bool
    # Programmed times, when the panel's timer table is known for its firmware:
    # per day (Monday first) up to two ("HH:MM", "HH:MM") on/off slots.
    days: tuple[tuple[tuple[str, str], ...], ...] | None = None
    # Astronomical timer: minutes after sunset and after sunrise (negative = before).
    astro: tuple[int, int] | None = None
    # Exceptions: ("dd/mm" from, "dd/mm" to, "HH:MM" on, "HH:MM" off)
    exceptions: tuple[tuple[str, str, str, str], ...] | None = None
    # a slot may have only its on or only its off time, the other "" (SmartLiving)
    single_times: bool = False
