"""A whole SmartLiving in memory, for any model and firmware: configuration and
live pages where SmartLeague's maps say, writes kept, commands recorded."""
from inim.smartliving import extras
from inim.smartliving.const import COMMANDS, MODELS
from inim.smartliving.maps import MAPS
from inim.smartliving.programming_maps import EVENT_TYPES, PROGRAMMING
from inim.smartliving.protocol import checksum

SERIAL = "1501160820002163"


class MemoryPanel:
    def __init__(self, model: str, firmware: str, family: str, smartlan_g: bool = True):
        self.model = next(m for m in MODELS.values() if m.name == model)
        self.map = m = MAPS[model, family]
        self.base = 0xFF0000 if smartlan_g else 0x010000
        self.mem: dict[tuple[int, int], int] = {}
        self.writes: list[tuple[int, int, bytes]] = []
        self.commands: list[tuple[int, bytes]] = []
        self.unknown: list[str] = []
        self.fail: set[tuple[int, int]] = set()
        zones, areas = self.model.zones, self.model.areas
        put, name = self.put, lambda items, n: b"".join(
            (items[i] if i < len(items) else "").encode().ljust(16) for i in range(n))
        code = model.removeprefix("SmartLiving ").zfill(5)
        put(0, 0x004000, f"{firmware} {code}  ".encode()[:12].ljust(12))
        put(0, 0x00FEA0, SERIAL.encode())
        # names, one table after the other, from 0x8100 up to 5.1 and 0 on 6.x (1050/10100)
        at = 0 if family == "6.0" and m["names_bank"] == 1 else 0x8100
        double = 2 if self.model.double_zones else 1
        if m["names_bank"] == m["events"][0] >> 16 and at < (m["events"][0] & 0xFFFF) + 9 * m["events"][1] and at + 0x2800 > (m["events"][0] & 0xFFFF):
            at = 0x2000
        ncodes, nkeys, ntimers = m["codes"][0], m["keys"][0], m["timers"][0]
        tables = [
            (0x4014, ["Casa", "Garage", "Notte"], areas), (0x4016, ["Porta", "Finestra", "Volume", "Sirena", "Luce"], zones * double),
            (0x4018, ["MARIO", "ANNA", "CODICE 003"], ncodes), (0x401A, ["Ingresso"], 30), (0x401C, ["Sala", "Camera"], 15),
            (0x401E, ["Esp uno"], 40), (0x4020, ["ROSSA", "BLU"], nkeys), (0x4022, [], 15), (0x4024, ["Totale", "Notte"], 30),
            (0x4026, ["LUCI", "TIMER 002"], ntimers), (0x4028, ["Rele", "OC1", "OC2"], 3), (0x402E, ["Sir uno"], 10),
        ]
        fixed = {0x4014: 0, 0x4016: 0xA0 if zones == 50 else 0xF0} if at == 0 else {}
        self.names = {}
        for pointer, items, count in tables:
            if pointer in (0x4018, 0x4020, 0x4026, 0x401A, 0x401C, 0x401E, 0x402E) and (model, family) == ("SmartLiving 10100", "6.0"):
                at = {0x4018: extras.CODE_NAMES_OFFSET, 0x4020: extras.KEY_NAMES_OFFSET, 0x401A: 0x13B0, 0x401C: 0x1590,
                      0x401E: 0x1680, 0x402E: 0x26D0, 0x4026: extras.TIMER_NAMES_OFFSET}[pointer]
            at = fixed.get(pointer, at)
            put(0, pointer, at.to_bytes(2, "little"))
            put(m["names_bank"], self.base + at, name(items, count))
            self.names[pointer] = at
            at += 16 * count
        if (model, family) == ("SmartLiving 10100", "6.0"):
            put(m["names_bank"], self.base + extras.PROGRAM_NAMES_OFFSET, name(["Allagamento"], 50))
            put(m["names_bank"], self.base + extras.PHONE_NAMES_OFFSET, name(["Mario casa"], 15))
        # programming: areas, outputs, keypads, readers, phones, events
        self.table = t = PROGRAMMING[model, family]
        offset, size = t["area_records"]
        self.cfg(offset, (bytes([30, 40, 60, 3, 0, 5, 0x20]) if size == 7 else bytes([30, 40, 3, 0, 5, 0x40 if family == "1.0" else 0x20])) * areas)
        self.cfg(t["fixed_outputs"], bytes([0x83, 3] * 3))
        if t["more_output_options"] is not None:
            self.cfg(t["more_output_options"], bytes(t["terminals"] + 3))
        keypad = bytes([7, 0, 1, 0, 0]) + b"\xff\xff\xff" * 11 + bytes([1])
        self.cfg(t["keypad_records"], keypad * t["keypads"])
        self.cfg(t["reader_records"], (bytes([3, 0]) + bytes([1, 0] * 4)) * t["readers"])
        offset, size = t["phone_records"]
        self.cfg(offset, b"0410000000".ljust(20, b"\xff").ljust(size, b"\x00") + (b"\xff" * 20).ljust(size, b"\x00") * (t["phones"] - 1))
        offset, size = t["event_records"]
        # zone 1 in alarm: output 4 on, first number called (also at the restore)
        out = 10 if size >= 19 else 8
        alarm = bytearray(size)
        alarm[0:4] = bytes([1, 0, 1, 0]); alarm[out] = 4
        counts = {"6.0": (431, 501, 916, 1511), "5.1": (424, 494, 904, 1494), "5.0": (361, 431, 841, 1431),
                  "3.0": (336, 406, 791, 1356)}.get(family, (274, 324, 639, 1084))
        events = counts[("505", "515", "1050", "10100").index(model.split()[-1])]
        assert EVENT_TYPES[family][0][0] == "Allarme zona"
        self.cfg(offset, bytes(alarm) + bytes(size * (events - 1)))
        if t["added_outputs"] is not None:
            self.cfg(t["added_outputs"], b"\xff" * 24)
        if t["siren_records"] is not None:
            # the green LED for zone 1 in alarm, off at the memory reset
            none = b"\xff\x7f"
            self.cfg(t["siren_records"], (bytes(2) + none * 19) * 10)
        if t["equations"] is not None:
            # NOT [zone 1 in alarm]; the others never programmed
            self.cfg(t["equations"], bytes.fromhex("00400000000c00e000").ljust(48, b"\x00") + b"\xff" * 48 * (t["programs"] - 1))
        # terminals: 1-3 zones on the panel (3 double), 4-5 outputs, 6 on expansion 1, 7 on keypad 1
        table = bytearray(b"\xff" * self.model.physical_terminals)
        for i in range(5):
            table[i] = i
        table[10] = 5
        table[self.model.physical_terminals - 2 * self.model.keypads] = 6
        self.cfg(m["terminal_table"], bytes(table))
        records = bytearray(12 * zones * double)
        for i in (3, 4):
            records[i * 12 + 11] = 1
        records[2 * 12 + 11] = 3
        for i in (0, 1, 2, 10, 11, 5, 6):       # SmartLeague's default thresholds
            records[12 * i:12 * i + 6] = bytes([16, 56, 91, 125, 180, 4 if i == 2 else 1])
        self.cfg(m["terminal_records"], bytes(records))
        zr = m["zone_record_size"]
        self.cfg(m["zone_records"], b"".join((bytes([1 << (i % 3), 0]) + bytes(zr - 2)) for i in range(zones * double)))
        srs = m["scenario_record_size"]
        self.cfg(m["scenario_records"], (bytes([0x21]) + bytes(srs - 2) + bytes([4])) + (bytes([0x04]) + bytes(srs - 1)) + bytes(srs * 28))
        # timers, codes, keys
        count, live, enable = m["timers"]
        put(0, live, b"\x01"); self.cfg(enable, b"\x01\x00\x00")
        size = m["timer_program"][1]
        fmt = extras.TIMER_FORMATS[size]
        day = extras.timer_day_bytes([("07:30", "08:15")], fmt)
        self.cfg(m["timer_program"][0], (day * 7).ljust(size, b"\xff") + b"\xff" * size * (count - 1))
        n, size, offset, enable = m["codes"]
        self.cfg(offset, bytes([3]) + bytes(size * n - 1)); self.cfg(enable, b"\x01".ljust((n + 7) // 8, b"\x00"))
        n, size, offset, enable, programmed = m["keys"]
        self.cfg(offset, bytes([1]) + bytes(size * n - 1)); self.cfg(enable, b"\x03".ljust((n + 7) // 8, b"\x00"))
        if programmed is not None:
            self.cfg(programmed, b"\x03")
        # peripherals: reader 1, keypads 1-2 (2 missing), expansion 1, siren 1
        for kind, mask in (("reader", 1), ("keypad", 3), ("expansion", 1), ("siren", 1)):
            if kind in m["present"]:
                self.cfg(m["present"][kind][0], bytes([mask]))
        put(0, m["missing"]["keypad"][0], b"\x02")
        # keypad 1: a thermostat, 21.5 degrees
        put(0, extras.THERMOSTAT_FLAG_ADDRESS, b"\x01")
        put(0, extras.THERMOSTAT_TEMP_ADDRESS, (215).to_bytes(2, "little"))
        if m["thermostat"]:
            bank, offset = m["thermostat"]
            put(bank, self.base + offset, bytes([1, 0, 100]) + bytes([110] * 192))
        put(0, m["zone_values"], b"".join(v.to_bytes(2, "little") for v in (425, 32, 425)) + b"\xff\xff" * 7)
        # live status: areas 1-3 disarmed, zones at rest and enabled
        # (each address is a page of its own there, not a byte)
        nibbles = areas // 2 + 1
        self.pages = {0x2000: bytearray([0x44] * nibbles) + bytes(40), 0x2001: b"\x55" * 60, 0x2002: b"\xff" * 30,
                      0x2003: bytes(30), 0x2004: bytes(4), 0x2005: bytes(20), 0x1FFE: bytes([3, 0, 0, 0])}
        base, _ = m["events"]
        event = (800_000_000).to_bytes(4, "little") + bytes.fromhex("0100" "01" "00" "80")
        put(base >> 16, self.base + (base & 0xFFFF), event * 3)
        put(m["event_head"][0] >> 16, self.base + (m["event_head"][0] & 0xFFFF), bytes([3, 0, 0, 0]))

    def put(self, bank, address, data):
        for i, b in enumerate(data):
            self.mem[bank, address + i] = b

    def cfg(self, offset, data):
        self.put(0, self.base + offset, data)

    async def exchange(self, protocol, request: bytes, answer_length: int) -> bytes:
        assert checksum(request[:7]) == request[7]
        bank, address = request[1], int.from_bytes(request[2:5], "big")
        # devices on the bus: SmartLAN/SI, operation 0x10 and type - 1
        if request[0] == 0x10:
            assert self.base == 0x010000
            address += 0x010000
        elif request[0] == 0x00 and self.base == 0x010000:
            assert address >> 16 < 2, f"plain read of a device through a SmartLAN/SI: {address:#x}"
        if request[0] == 0x11:   # SmartLAN/SI: type 0xFC, the thermostats
            assert self.base == 0x010000 and address >> 16 == 0xFC
            address = 0x010000 + (address & 0xFFFF)
            assert (bank, address) in self.mem
            self.writes.append((bank, address, request[8:]))
            self.put(bank, address, request[8:])
            return bytes([checksum(request[8:])])
        if request[0] == 0x01:
            payload = request[8:]
            if address in COMMANDS:
                assert COMMANDS[address] == len(payload)
                self.commands.append((address, payload))
            else:
                self.writes.append((bank, address, payload))
                assert address >> 16 in ((0xFF, 0xFD) if self.base == 0xFF0000 else (0x01,))
                if address >> 16 == 0xFD:
                    address += 0x020000
                assert (bank, address) in self.mem, f"write out of the known memory {bank:02x}:{address:06x}"
                self.put(bank, address, payload)
            return bytes([checksum(payload)])
        if (bank, address) in self.fail:
            raise ConnectionError("simulated failure")
        length = request[6]
        if bank == 0 and address in self.pages:
            answer = bytes(self.pages[address][:length]).ljust(length, b"\x00")
            return answer if protocol._key is not None else answer + bytes([checksum(answer)])
        if (bank, address) not in self.mem and (bank, address + length - 1) not in self.mem:
            self.unknown.append(f"{bank:02x}:{address:06x}+{length}")
        answer = bytes(self.mem.get((bank, address + i), 0) for i in range(length))
        return answer if protocol._key is not None else answer + bytes([checksum(answer)])
