from array import array
import unittest

from basil.HL.i2c_eeprom import EepromI2C, EepromImage, EepromParser, Header, Tag


class FakeI2C:
    def __init__(self):
        self.payloads = []
        self.pending_nacks = 0
        self.poll_count = 0

    def write(self, address, data):
        payload = bytes(data)
        if payload:
            self.payloads.append((address, payload))
            self.pending_nacks = 2
        else:
            self.poll_count += 1
            if self.pending_nacks:
                self.pending_nacks -= 1
                raise IOError("i2c:Transfer not acknowledged")


class FakeMemoryI2C(FakeI2C):
    def __init__(self, size):
        super().__init__()
        self.memory = bytearray(size)
        self.read_address = 0

    def write(self, address, data):
        payload = bytes(data)
        if len(payload) == 2:
            self.read_address = int.from_bytes(payload, "big")
            return
        if payload:
            write_address = int.from_bytes(payload[:2], "big")
            self.memory[write_address:write_address + len(payload) - 2] = payload[2:]
        super().write(address, data)

    def read(self, address, size):
        data = self.memory[self.read_address:self.read_address + size]
        self.read_address += size
        return array("B", data)


class TestEepromI2C(unittest.TestCase):
    def test_image_is_a_member_and_is_used_by_parse(self):
        intf = FakeI2C()
        eeprom = EepromI2C(intf, {"base_addr": 0xA2, "eeprom_size": 16384, "page_size": 32})
        eeprom.image.add(Tag.SERIAL_NUMBER, b"21")

        parsed = eeprom.parse()

        self.assertIsInstance(eeprom.image, EepromImage)
        self.assertNotIsInstance(eeprom, EepromImage)
        self.assertEqual(parsed.get(Tag.SERIAL_NUMBER), b"21")
        with self.assertRaises(TypeError):
            eeprom.image.add(2, b"21")
        with self.assertRaises(TypeError):
            parsed.get(2)

    def test_write_and_read_image_round_trip(self):
        intf = FakeMemoryI2C(16384)
        eeprom = EepromI2C(intf, {"base_addr": 0xA2, "eeprom_size": 16384, "page_size": 32})
        eeprom.image.add("HW_REVISION", b"1.2.a")
        eeprom.image.add("PRODUCT_STRING1", b"BDAQ Core Board")

        eeprom.write_image(0x10)
        parsed = eeprom.read_image(0x10)

        self.assertEqual(parsed.get(Tag.HW_REVISION), b"1.2.a")
        self.assertEqual(parsed.get("PRODUCT_STRING1"), b"BDAQ Core Board")
        self.assertEqual(parsed.header.version, 1)
        self.assertEqual(parsed.header.version, eeprom.image.header.version)
        self.assertIn("b'1.2.a'", str(parsed))
        self.assertIn("'tag_name': 'HW_REVISION'", str(parsed))

    def test_rejects_unsupported_image_version(self):
        image = Header(2, 0, 0).pack()

        with self.assertRaisesRegex(ValueError, "Unsupported EEPROM image version: 2"):
            EepromParser(image)

    def test_write_uses_one_byte_transactions_and_ack_polling(self):
        intf = FakeI2C()
        eeprom = EepromI2C(intf, {"base_addr": 0xA2, "eeprom_size": 16384, "page_size": 32})

        eeprom._write(0x10, b"\xA5\x5A")

        self.assertEqual(
            intf.payloads,
            [(0xA2, b"\x00\x10\xA5"), (0xA2, b"\x00\x11\x5A")],
        )
        self.assertEqual(intf.poll_count, 6)


if __name__ == "__main__":
    unittest.main()
