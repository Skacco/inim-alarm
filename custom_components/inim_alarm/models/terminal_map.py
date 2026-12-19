"""Where a Prime terminal is: panel, expansion, keypad, home-automation module
or virtual terminal, and its clamp ("Espans. 05 T03", as Prime/STUDIO writes it).

Native zone and output ids are terminal ids, numbered by position (checked on a
Prime120 4.07 against Prime/STUDIO's "Terminale fisico" column):
  0-9       panel T01-T10
  10-509    expansions 1-100, 5 terminals each
  510-569   keypads 1-30, 2 terminals each
  570-584   virtual terminals, block 1 (15)
  585-984   home-automation modules, 4 terminals each (T01-T02 inputs, T03-T04 outputs)
  985-999   virtual terminals, block 2 (15)
The second zone of a double zone ("T01D") is its terminal + 1005.

Outputs 1005-1009 are not terminals: they are the panel board's own outputs,
in Prime/STUDIO's order (Relè, Uscita1, Uscita2, +Aux1, +Aux2); see output_position.
"""
from __future__ import annotations

from typing import NamedTuple

DOUBLE_ZONE_OFFSET = 1005
BOARD_OUTPUTS = ("Relè", "Uscita1", "Uscita2", "+Aux1", "+Aux2")
BOARD_OUTPUTS_FIRST = 1005

# (kind, first id, terminals per device, devices)
_RANGES = (
    ("centrale", 0, 10, 1),
    ("espansione", 10, 5, 100),
    ("tastiera", 510, 2, 30),
    ("virtuale", 570, 15, 1),
    ("modulo", 585, 4, 100),
    ("virtuale2", 985, 15, 1),
)


class TerminalPosition(NamedTuple):
    kind: str        # centrale, scheda (board outputs), espansione, tastiera, modulo, virtuale
    device: int      # 1-based device (expansion, keypad, module; virtual block)
    terminal: int    # 1-based clamp
    double: bool     # second zone of a double zone

    @property
    def label(self) -> str:
        t = f"T{self.terminal:02}{'D' if self.double else ''}"
        if self.kind == "centrale":
            return f"Centrale {t}"
        if self.kind == "scheda":
            return BOARD_OUTPUTS[self.terminal - 1]
        if self.kind == "espansione":
            return f"Espans. {self.device:02} {t}"
        if self.kind == "tastiera":
            return f"Tastiera {self.device:02} {t}"
        if self.kind == "modulo":
            return f"Mod.dom {self.device:02} {t}"
        return f"TermVirt{self.device} {self.terminal:02}"


def terminal_position(terminal_id: int) -> TerminalPosition | None:
    double = False
    if terminal_id >= DOUBLE_ZONE_OFFSET:
        terminal_id -= DOUBLE_ZONE_OFFSET
        double = True
        if terminal_id >= 570:          # only wired terminals have a second zone
            return None
    for kind, first, size, count in _RANGES:
        if first <= terminal_id < first + size * count:
            index = terminal_id - first
            if kind.startswith("virtuale"):
                return TerminalPosition("virtuale", 2 if kind == "virtuale2" else 1, index + 1, double)
            return TerminalPosition(kind, index // size + 1, index % size + 1, double)
    return None


def zone_positions(zones) -> dict[int, TerminalPosition]:
    """{zone id: position} from the zones' own terminals ((zone id, terminal id) pairs).

    A zone's id is not always its terminal (a PR060 numbers double zones and keypad
    zones differently from a PR120), so the terminal the panel gives each zone is
    used. Two zones on one terminal: the higher zone id is the double one ("T01D").
    """
    by_terminal: dict[int, list[int]] = {}
    for zone_id, terminal_id in zones:
        if terminal_id is not None:
            by_terminal.setdefault(terminal_id, []).append(zone_id)
    out: dict[int, TerminalPosition] = {}
    for terminal_id, ids in by_terminal.items():
        pos = terminal_position(terminal_id)
        if pos is None or pos.double:
            continue
        for i, zone_id in enumerate(sorted(ids)):
            out[zone_id] = pos._replace(double = i > 0)
    return out


def double_zone_pairs(zones) -> dict[int, int]:
    """{double zone id: its main zone id} from (zone id, terminal id) pairs.

    Same rule as zone_positions: two zones on one terminal, the higher zone id is
    the double one ("T01D").
    """
    by_terminal: dict[int, list[int]] = {}
    for zone_id, terminal_id in zones:
        if terminal_id is not None:
            by_terminal.setdefault(terminal_id, []).append(zone_id)
    out: dict[int, int] = {}
    for terminal_id, ids in by_terminal.items():
        pos = terminal_position(terminal_id)
        if pos is None or pos.double:
            continue
        ids = sorted(ids)
        for zone_id in ids[1:]:
            out[zone_id] = ids[0]
    return out


def zone_order(zone_ids, doubles: dict[int, int]) -> list[int]:
    """Zone ids in panel order, each double zone right after its main zone
    (often the two leaves of the same window)."""
    ids = sorted(zone_ids)
    present = set(ids)
    by_main: dict[int, list[int]] = {}
    for double, main in doubles.items():
        if double in present and main in present:
            by_main.setdefault(main, []).append(double)
    out: list[int] = []
    for zone_id in ids:
        if doubles.get(zone_id) in present and zone_id in by_main.get(doubles[zone_id], []):
            continue
        out.append(zone_id)
        out.extend(sorted(by_main.get(zone_id, [])))
    return out


def output_position(output_id: int) -> TerminalPosition | None:
    """Like terminal_position, but outputs 1005-1009 are the board's own
    outputs (an output has no double zone)."""
    if BOARD_OUTPUTS_FIRST <= output_id < BOARD_OUTPUTS_FIRST + len(BOARD_OUTPUTS):
        return TerminalPosition("scheda", 1, output_id - BOARD_OUTPUTS_FIRST + 1, False)
    if output_id >= DOUBLE_ZONE_OFFSET:
        return None
    return terminal_position(output_id)
