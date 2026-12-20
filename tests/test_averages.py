"""Tests for the running averages of temperature and humidity."""
import asyncio
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

from pypanasmart.core import core, DEHUMIDIFIER_COMMAND_LIST  # noqa: E402
from pypanasmart.PanasonicAppliance import (  # noqa: E402
    AVERAGE_SAMPLES, PanasonicAppliance)


def dehumidifier():
    dev = {'DeviceID': 1, 'DeviceType': 4, 'NickName': 'X', 'AreaID': 7,
           'ModelType': 'NNW-L', 'Model': 'F-YV34NNK', 'GWID': '02a0b0000003',
           'auth': 'x', 'CommandList': DEHUMIDIFIER_COMMAND_LIST}
    return PanasonicAppliance(dev, core())


def test_no_reading_gives_none():
    a = dehumidifier()
    assert a.get_current_humidity_average() is None
    assert a.get_inside_temperature_average() is None
    assert a.get_outside_temperature_average() is None


def test_humidity_flicker_is_smoothed():
    a = dehumidifier()
    readings = iter([55, 56, 55, 56])

    async def device_status(device, services):
        return [{'status': '3'}, {'status': str(next(readings))},
                {'status': '0'}]

    a.core.device_status = device_status
    for _ in range(4):
        asyncio.run(a.async_update_humidity())
    assert a.get_current_humidity() == 56
    assert a.get_current_humidity_average() == 55.5


def test_average_keeps_only_last_samples():
    a = dehumidifier()
    for value in [10] * AVERAGE_SAMPLES + [20] * AVERAGE_SAMPLES:
        a._sample('inside_temperature', value)
    assert a.get_inside_temperature_average() == 20.0
    a._sample('outside_temperature', 21)
    a._sample('outside_temperature', 22)
    assert a.get_outside_temperature_average() == 21.5
