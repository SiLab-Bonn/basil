#
# ------------------------------------------------------------
# Copyright (c) All rights reserved
# SiLab, Institute of Physics, University of Bonn
# ------------------------------------------------------------
#

import struct
import time
import zlib
from array import array
from dataclasses import dataclass

from basil.HL.HardwareLayer import HardwareLayer


# helper functions for data structures
def u16(value):
    """Pack an integer as an unsigned 16-bit little-endian value."""
    return struct.pack("<H", value)

def u32(value):
    """Pack an integer as an unsigned 32-bit little-endian value."""
    return struct.pack("<I", value)

def u64(value):
    """Pack an integer as an unsigned 64-bit little-endian value."""
    return struct.pack("<Q", value)

def i32(value):
    """Pack an integer as a signed 32-bit little-endian value."""
    return struct.pack("<i", value)

def ascii_string(value: str) -> bytes:
    """Encode a string as ASCII bytes."""
    return value.encode("ascii")

def float32(value):
    """Pack a floating-point number as a 32-bit little-endian value."""
    return struct.pack("<f", value)

def decode_u16(data):
    """Decode an unsigned 16-bit little-endian value."""
    return struct.unpack("<H", data)[0]

def decode_u32(data):
    """Decode an unsigned 32-bit little-endian value."""
    return struct.unpack("<I", data)[0]

def decode_u64(data):
    """Decode an unsigned 64-bit little-endian value."""
    return struct.unpack("<Q", data)[0]

def decode_i32(data):
    """Decode a signed 32-bit little-endian value."""
    return struct.unpack("<i", data)[0]

def decode_float32(data):
    """Decode a 32-bit little-endian floating-point value."""
    return struct.unpack("<f", data)[0]

def decode_ascii_string(data: bytes) -> str:
    """Decode ASCII bytes as a string."""
    return data.decode("ascii")




# EEPROM image format:
# Header (16 bytes)
# 8 bytes: magic ("BDAQCORE")
# 2 bytes: version
# 2 bytes: total length of TLV data
# 4 bytes: CRC32

MAGIC = b"BDAQCORE"
HEADER_FORMAT = "<8sHHI"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)

TLV_HEADER_FORMAT = "<HH"
TLV_HEADER_SIZE = struct.calcsize(TLV_HEADER_FORMAT)
IMAGE_FORMAT_VERSION = 1

@dataclass
class Header:
    version: int
    total_length: int
    crc32: int

    def pack(self):
        return struct.pack(
            HEADER_FORMAT,
            MAGIC,
            self.version,
            self.total_length,
            self.crc32,
        )

    @staticmethod
    def unpack(data):
        magic, version, total_length, crc32 = \
            struct.unpack(HEADER_FORMAT, data[:HEADER_SIZE])

        if magic != MAGIC:
            raise ValueError("Invalid magic")

        return Header(version, total_length, crc32)

# Version 1 TLV format: name length, value length, UTF-8 name, value.
@dataclass
class TLV:
    tag: str
    value: bytes

    def pack(self):
        tag_bytes = self.tag.encode("utf-8")
        if not tag_bytes:
            raise ValueError("EEPROM tag name cannot be empty")
        if len(tag_bytes) > 0xFFFF or len(self.value) > 0xFFFF:
            raise ValueError("EEPROM tag name and value must fit in 16 bits")
        return (
            struct.pack(
                TLV_HEADER_FORMAT,
                len(tag_bytes),
                len(self.value)
            )
            + tag_bytes
            + self.value
        )

    @staticmethod
    def unpack(data, offset):
        tag_length, value_length = struct.unpack(
            TLV_HEADER_FORMAT,
            data[offset:offset + TLV_HEADER_SIZE]
        )

        offset += TLV_HEADER_SIZE
        tag_end = offset + tag_length
        value_end = tag_end + value_length
        if value_end > len(data):
            raise ValueError("Truncated EEPROM TLV record")
        tag = data[offset:tag_end].decode("utf-8")
        value = data[tag_end:value_end]
        return TLV(tag, value), value_end

class EepromImage:
    """EEPROM image containing a versioned header and TLV records."""

    def __init__(self, version=IMAGE_FORMAT_VERSION):
        if version != IMAGE_FORMAT_VERSION:
            raise ValueError(f"Only EEPROM image version {IMAGE_FORMAT_VERSION} can be created")
        self.header = Header(version=version, total_length=0, crc32=0)
        self.records = []

    def add(self, tag, value_bytes):
        """Add a named tag and value record to the EEPROM image."""
        if not isinstance(tag, str):
            raise TypeError("EEPROM tags must be names, not numeric IDs")
        if not tag:
            raise ValueError("EEPROM tag name cannot be empty")
        self.records.append(TLV(tag, value_bytes))

    def serialize(self):
        """Serialize the EEPROM image into a header and TLV records."""

        tlv_data = b"".join(
            record.pack()
            for record in self.records
        )

        crc = zlib.crc32(tlv_data)
        if len(tlv_data) > 0xFFFF:
            raise ValueError("EEPROM image data must fit in 16 bits")

        header = Header(
            version=self.header.version,
            total_length=len(tlv_data),
            crc32=crc
        )

        return header.pack() + tlv_data

class EepromParser:  # pylint: disable=too-few-public-methods
    """Parse and retrieve records from a serialized EEPROM image."""

    def __init__(self, image):
        self.image = image

        self.header = Header.unpack(
            image[:HEADER_SIZE]
        )

        tlv_data = image[
            HEADER_SIZE:
            HEADER_SIZE + self.header.total_length
        ]
        if len(tlv_data) != self.header.total_length:
            raise ValueError("Truncated EEPROM image")

        crc = zlib.crc32(tlv_data)

        if crc != self.header.crc32:
            raise ValueError(
                f"CRC mismatch "
                f"(expected 0x{self.header.crc32:08X}, "
                f"got 0x{crc:08X})"
            )

        self.records = {}

        offset = 0
        if self.header.version != IMAGE_FORMAT_VERSION:
            raise ValueError(f"Unsupported EEPROM image version: {self.header.version}")

        while offset < len(tlv_data):
            record, offset = TLV.unpack(tlv_data, offset)
            self.records[record.tag] = record.value

    def get(self, tag):
        """Return the value associated with a tag name."""
        if not isinstance(tag, str):
            raise TypeError("EEPROM tags must be accessed by name")
        return self.records.get(tag)

    def __repr__(self):
        records = []
        for key, value in self.records.items():
            records.append({"key": key, "value": value})
        return f"{type(self).__name__}(header={self.header!r}, records={records!r})"

class EepromI2C(HardwareLayer):
    """EEPROM 24LC128

    Reading and writing EEPROM 24LC128 via I2C interface.
    """

    WRITE_ACK_TIMEOUT = 0.1
    ACK_POLL_INTERVAL = 0.000

    def __init__(self, intf, conf):
        HardwareLayer.__init__(self, intf, conf)
        self.image = EepromImage()
        self.set_configuration(conf)

    def get_configuration(self):
        """Return the current EEPROM configuration."""
        return self._conf

    def set_configuration(self, conf):
        """Set the EEPROM configuration."""
        self._conf = conf
        self._base_addr = conf["base_addr"] 
        self._eeprom_size = conf["eeprom_size"]
        self._page_size = conf["page_size"]

    @property
    def is_ready(self):
        """Return whether the I2C interface is ready."""
        return self._intf is not None and self._intf.is_ready()

    def parse(self, image=None):
        """Parse an EEPROM image and return an EepromParser instance."""
        if image is None:
            image = self.image.serialize()
        return EepromParser(image)

    def write_image(self, address=0):
        """Write the configured image to EEPROM at the given address."""
        self._write(address, self.image.serialize())

    def read_image(self, address=0):
        """Read and parse an EEPROM image from the given address."""
        header_data = bytes(self._read(address, HEADER_SIZE))
        header = Header.unpack(header_data)
        image_data = header_data + bytes(
            self._read(address + HEADER_SIZE, header.total_length)
        )
        return self.parse(image_data)

    def _read(self, address, size):
        """Read data from the EEPROM starting at the given memory address."""
        if address < 0 or size < 0 or address + size > self._eeprom_size:
            raise ValueError("EEPROM read exceeds address range")
        if size == 0:
            return array("B")

        data = array("B")
        offset = 0
        while offset < size:
            chunk_size = min(self._page_size, size - offset)
            self._intf.write(
                self._base_addr,
                array("B", struct.pack(">H", address + offset)),
            )
            data.extend(self._intf.read(self._base_addr | 1, size=chunk_size))
            offset += chunk_size

        return data

    def _wait_for_write_complete(self, address):
        deadline = time.monotonic() + self.WRITE_ACK_TIMEOUT
        while True:
            try:
                self._intf.write(self._base_addr, array("B"))
                return
            except IOError as error:
                if str(error) != "i2c:Transfer not acknowledged":
                    raise
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"EEPROM did not acknowledge write at address 0x{address:04X}"
                    ) from error
                #time.sleep(self.ACK_POLL_INTERVAL)  # no need to sleep, as the I2C access latency good enough

    def _write(self, address, data):
        """Write data one byte at a time and poll for each write cycle to finish."""
        data = array("B", data)

        if address < 0 or address + len(data) > self._eeprom_size:
            raise ValueError("EEPROM write exceeds address range")

        for offset, value in enumerate(data):
            current_address = address + offset
            payload = array("B", struct.pack(">H", current_address) + bytes((value,)))
            self._intf.write(self._base_addr, payload)
            self._wait_for_write_complete(current_address)