# ------------------------------------------------------------
# SiTCP throughput test
# Reads data for a couple of seconds and displays the data rate
#
# Copyright (c) All rights reserved
# SiLab, Physics Institute, University of Bonn
# ------------------------------------------------------------
#
import logging
import os
import time

import numpy as np
from numpy.f2py import test

from basil.dut import Dut
from basil.HL.i2c_eeprom import (
    EepromI2C, EepromParser, Header, HEADER_SIZE, decode_ascii_string,
)


bdaq = Dut("bdaq_core.yaml")
bdaq.init()

logging.basicConfig(level=logging.INFO)

logging.info("Starting EEPROM write/read test ...")

eeprom_conf = {
    "base_addr": 0xa2,
    "eeprom_size": 16384,
    "page_size": 32
}

def format_bytes(data):
    return " ".join(f"{byte:02X}" for byte in data)

def test_eeprom():
    DATA_SIZE = 32
    ADDRESS = 0
    test_write = os.urandom(DATA_SIZE)

    eeprom._write(ADDRESS, test_write)
    print("write", format_bytes(test_write))

    test_read = eeprom._read(ADDRESS, DATA_SIZE)
    print("read ", format_bytes(test_read))

    if bytes(test_read) == test_write:
        print("Success")
    else:
        print("Error: Readback does not match written data.")


eeprom = EepromI2C(bdaq["I2C_DRV"], eeprom_conf)
# eeprom.image.add("PRODUCT_STRING", b"BDAQ Core Board")
# eeprom.image.add("SERIAL_NUMBER", b"011")
# eeprom.image.add("HW_REVISION", b"1.2.a")
# eeprom.image.add("XADC_OFFSET", b"0.000")
# eeprom.image.add("XADC_GAIN", b"1.000")

#eeprom.write_image()
parsed_image = eeprom.read_image()
print(parsed_image)

# logging.info("Starting data test ...")

# bdaq["CONTROL"]["EN"] = 0
# bdaq["CONTROL"].write()
# bdaq
#["CONTROL"]["EN"] = 1
# bdaq
#["CONTROL"].write()

# start = 0

# for i in range(10):
#     time.sleep(1)

#     fifo_data = bdaq
#["FIFO"].get_data()
#     data_size = len(fifo_data)
#     data_gen = np.linspace(start, data_size - 1 + start, data_size, dtype=np.int32)

#     comp = fifo_data == data_gen
#     logging.info("%s: %.2f Mbits checked. OK?: %s" % (i, float(32 * data_size) / pow(10, 6), comp.all()))
#     start += data_size

# bdaq
#["CONTROL"]["EN"] = 0  # stop data source
# bdaq
#["CONTROL"].write()

# logging.info("Starting speed test ...")

# testduration = 10
# total_len = 0
# tick = 0
# tick_old = 0
# start_time = time.time()

# bdaq
#["CONTROL"]["EN"] = 1
# bdaq
#["CONTROL"].write()

# while time.time() - start_time < testduration:
#     data = bdaq
#["FIFO"].get_data()
#     total_len += len(data) * 4 * 8
#     time.sleep(0.01)
#     tick = int(time.time() - start_time)
#     if tick != tick_old:
#         logging.info("Time: %f s" % (time.time() - start_time))
#         tick_old = tick

# bdaq
#["CONTROL"]["EN"] = 0x0  # stop data source
# bdaq
#["CONTROL"].write()

# logging.info(
#     "Bytes received: %s, average data rate: %s Mbit/s" % (total_len, round((total_len / 1e6 / testduration), 2))
# )
