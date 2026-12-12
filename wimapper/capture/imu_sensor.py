"""MPU-9250 style 9-axis IMU read over I2C. ``smbus2`` is imported lazily (Pi-only extra)."""

import math
import struct
import time

from wimapper.model import ImuSample

_G = 9.80665
_MPU_PWR_MGMT_1, _MPU_INT_PIN_CFG = 0x6B, 0x37
_MPU_ACCEL, _MPU_GYRO = 0x3B, 0x43
_MAG_ADDR, _MAG_ST1, _MAG_CNTL1 = 0x0C, 0x02, 0x0A


class ImuSensor:
    """Reads accel (m/s^2), gyro (rad/s) and magnetometer (uT) from an MPU-9250 on I2C."""

    def __init__(self, bus: int = 1, address: int = 0x68):
        import smbus2  # lazy: laptops that only process sessions do not have it

        self._bus = smbus2.SMBus(bus)
        self._addr = address
        self._bus.write_byte_data(address, _MPU_PWR_MGMT_1, 0x00)  # wake the chip
        self._bus.write_byte_data(address, _MPU_INT_PIN_CFG, 0x02)  # expose magnetometer
        time.sleep(0.05)
        self._bus.write_byte_data(_MAG_ADDR, _MAG_CNTL1, 0x16)  # 16-bit, continuous 100 Hz
        self._mag = (0.0, 0.0, 0.0)

    def _vec(self, addr: int, reg: int, order: str) -> tuple[int, int, int]:
        """Read three signed 16-bit values starting at ``reg``."""
        raw = bytes(self._bus.read_i2c_block_data(addr, reg, 6))
        return struct.unpack(order, raw)

    def read(self) -> ImuSample:
        """Take one reading, timestamped with the wall clock (Unix epoch seconds)."""
        ax, ay, az = (v / 16384.0 * _G for v in self._vec(self._addr, _MPU_ACCEL, ">hhh"))  # +/-2 g
        gx, gy, gz = (math.radians(v / 131.0) for v in self._vec(self._addr, _MPU_GYRO, ">hhh"))  # +/-250 dps
        if self._bus.read_byte_data(_MAG_ADDR, _MAG_ST1) & 0x01:  # new magnetometer data ready
            mx, my, mz = (v * 0.15 for v in self._vec(_MAG_ADDR, 0x03, "<hhh"))
            self._mag = (mx, my, mz)
        return ImuSample(time.time(), ax, ay, az, gx, gy, gz, *self._mag)
