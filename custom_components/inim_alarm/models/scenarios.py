from dataclasses import dataclass


@dataclass(frozen=True)
class UnifiedScenario:
    scenario_id: int
    label: str
    active: bool | None
    # The panel can report several scenarios as active at once (all those
    # whose areas match); `current` marks the one known to be activated.
    current: bool = False
    # output the scenario turns on (SmartLiving), its name
    output: str | None = None

    ### Special methods
    def __hash__(self) -> int:
        return hash(self.scenario_id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UnifiedScenario):
            return NotImplemented

        return self.scenario_id == other.scenario_id


def current_scenario(scenarios, preferred=()) -> UnifiedScenario | None:
    """The active scenario.

    The one known to be activated; otherwise, of the active ones, the first in
    `preferred` (the alarm panel modes, strongest first: a stronger scenario
    leaves the weaker ones active too); otherwise the first active one.
    """
    values = list((scenarios or {}).values())
    known = next((s for s in values if s.active and getattr(s, "current", False)), None)
    if known is not None:
        return known
    active = {s.scenario_id: s for s in values if s.active}
    for scenario_id in preferred:
        if scenario_id in active:
            return active[scenario_id]
    return next(iter(active.values()), None)


# Alarm panel commands, strongest first.
_STRENGTH = ("arm_vacation", "arm_away", "arm_night", "arm_home", "arm_custom_bypass")


def scenario_preference(commands) -> list[int]:
    """Scenario ids of the alarm panel commands, strongest first."""
    commands = commands or {}
    result = []
    for command in _STRENGTH:
        value = commands.get(command)
        if value is not None and str(value).strip() != "":
            result.append(int(value))
    return result
