"""Peripheral entities, all inside the "Periferiche" device."""
from types import SimpleNamespace

from inim.prime.native.peripherals import Peripheral

from custom_components.inim_alarm.entities import peripheral as pe


def _coordinator(data):
    return SimpleNamespace(data = data, serial_number = "SN1", last_update_success = True)


KEYPAD = Peripheral("keypad", 2, "Tast. Garage", "5.20", 13.065, True, None, {"status": [False, True]})
EXPANSION = Peripheral("expansion", 1, None, "1.05", 12.4, False, None, {"status": [False, False]})
ISOLATOR = Peripheral("isolator", 1, None, None, 13.5, False, False)


def test_peripheral_entities_in_one_device():
    coordinator = _coordinator({("keypad", 2): KEYPAD, ("expansion", 1): EXPANSION})
    volts = pe.PeripheralVoltageSensor(coordinator, KEYPAD)
    info = volts.device_info
    assert info["name"] == "Periferiche" and info["identifiers"] == {(pe.DOMAIN, "SN1_peripherals")}
    assert "via_device" not in info
    assert volts.name == "Tastiera 2 Tast. Garage Tensione"
    assert volts.extra_state_attributes == {"tipo": "Tastiera", "indirizzo": 2, "firmware": "5.20"}
    assert pe.PeripheralTamperBinarySensor(coordinator, KEYPAD).name == "Tastiera 2 Tast. Garage Tamper"
    assert volts.native_value == 13.065 and volts.entity_registry_enabled_default is False
    assert volts.unique_id == "SN1_peripheral_keypad_2_voltage"
    coordinator.data = {}
    assert not volts.available


def test_status_bits_wait_for_the_mapping(monkeypatch):
    coordinator = _coordinator({("keypad", 2): KEYPAD, ("expansion", 1): EXPANSION, ("isolator", 1): ISOLATOR})
    # missing not verified yet: only the tamper entities
    monkeypatch.setattr(pe, "PERIPHERAL_MISSING_STATUS", None)
    assert [type(e).__name__ for e in pe.peripheral_entities(coordinator, "binary_sensor")] == ["PeripheralTamperBinarySensor"] * 2
    assert [type(e).__name__ for e in pe.summary_entities(coordinator, "binary_sensor")] == ["PeripheralsTamperedBinarySensor"]
    monkeypatch.setattr(pe, "PERIPHERAL_TAMPER_STATUS", 1)
    monkeypatch.setattr(pe, "PERIPHERAL_MISSING_STATUS", 0)
    names = sorted(type(e).__name__ for e in pe.peripheral_entities(coordinator, "binary_sensor"))
    assert names == ["PeripheralMissingBinarySensor"] * 2 + ["PeripheralTamperBinarySensor"] * 2
    tampered, missing = pe.summary_entities(coordinator, "binary_sensor")
    assert tampered.is_on and tampered.extra_state_attributes == {"periferiche": ["Tastiera 2 Tast. Garage"]}
    assert not missing.is_on


def test_summary_voltage_and_list():
    coordinator = _coordinator({("keypad", 2): KEYPAD, ("expansion", 1): EXPANSION, ("isolator", 1): ISOLATOR})
    lowest, count = pe.summary_entities(coordinator, "sensor")
    assert lowest.native_value == 12.4
    assert lowest.extra_state_attributes["periferica"] == "Espansione 1"
    assert lowest.extra_state_attributes["tensioni"]["Tastiera 2 Tast. Garage"] == round(13.065, 2)
    assert count.native_value == 3
    assert {"nome": "Isolatore 1", "tipo": "Isolatore", "firmware": None, "tensione": 13.5} in count.extra_state_attributes["elenco"]
