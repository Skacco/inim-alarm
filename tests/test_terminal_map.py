"""Terminal positions, against Prime/STUDIO's "Terminale fisico" column (PR120 4.07)."""
import importlib.util
import pathlib

_spec = importlib.util.spec_from_file_location(
    "terminal_map", pathlib.Path(__file__).parents[1] / "custom_components/inim_alarm/models/terminal_map.py")
tm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tm)


def label(tid):
    pos = tm.terminal_position(tid)
    return pos.label if pos else None


def test_positions():
    assert label(0) == "Centrale T01"          # Vol.garage
    assert label(9) == "Centrale T10"          # Tamper sirene
    assert label(7) == "Centrale T08"          # CARRAIO
    assert label(10) == "Espans. 01 T01"       # Vol.cam.matrim.
    assert label(42) == "Espans. 07 T03"       # STATO IMPIANTO
    assert label(44) == "Espans. 07 T05"       # SoccorritoreHelp
    assert label(1020) == "Espans. 02 T01D"    # Cancello campo
    assert label(1026) == "Espans. 03 T02D"    # Est.rampa
    assert label(510) == "Tastiera 01 T01"     # Basculante
    assert label(514) == "Tastiera 03 T01"     # Est.cameraAurora
    assert label(570) == "TermVirt1 01"        # Apri zip Niky
    assert label(580) == "TermVirt1 11"        # Apri Niky 1/2
    assert label(603) == "Mod.dom 05 T03"      # Luce palla
    assert label(604) == "Mod.dom 05 T04"      # Luce sala
    assert label(615) == "Mod.dom 08 T03"      # Luce garage
    assert label(985) == "TermVirt2 01"
    assert label(999) == "TermVirt2 15"
    assert label(1600) is None


def test_board_outputs():
    # ids read from a PR120 4.07 (native), names as in Prime/STUDIO's Uscite table
    assert tm.output_position(1005).label == "Relè"       # SIRENA RELE'
    assert tm.output_position(1006).label == "Uscita1"    # GARAGEAPERTO
    assert tm.output_position(1009).label == "+Aux2"      # USCITA AUX 002
    assert tm.output_position(1010) is None
    assert tm.output_position(6).label == "Centrale T07"  # *CARRAIO TIMER*
    assert tm.output_position(8).label == "Centrale T09"  # USCITA PEDONALE
    assert tm.output_position(30).label == "Espans. 05 T01"  # APERTURA NIOZEN


def test_zone_positions_follow_the_panel_terminals():
    from custom_components.inim_alarm.models.terminal_map import zone_positions
    # a PR060 numbers keypad and double zones its own way: the terminal decides
    pos = zone_positions([(3, 10), (40, 10), (61, 510), (7, 11)])
    assert pos[3].label == "Espans. 01 T01"
    assert pos[40].label == "Espans. 01 T01D"
    assert pos[61].label == "Tastiera 01 T01"
    assert pos[7].label == "Espans. 01 T02"
