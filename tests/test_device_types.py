"""Purifier, ERV, dryer, washer and fridge support from the bundled catalog.
These types were never tried on real appliances; the tests check that the
catalog lists turn into the right features and values."""
import asyncio
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

from pypanasmart import catalog, features as feat  # noqa: E402
from pypanasmart.core import core, UJ_COMMAND_LIST  # noqa: E402
from pypanasmart.PanasonicAppliance import PanasonicAppliance  # noqa: E402
from test_features import FakeModule  # noqa: E402


def keys(features):
    return {(f.key, f.platform) for f in features}


def appliance(model_type, states, nick='Test'):
    command_list = catalog.bundled_command_list(model_type)
    dev = {'DeviceID': 1, 'DeviceType': int(command_list['DeviceType']),
           'NickName': nick, 'AreaID': None, 'ModelType': model_type,
           'Model': model_type, 'GWID': 'AABBCCDDEEFF', 'auth': '',
           'CommandList': command_list}
    c = core()
    module = FakeModule(states)
    c.local_modules[dev['GWID']] = module
    return PanasonicAppliance(dev, c), module


def test_catalog_is_bundled_and_indexed():
    assert catalog.bundled_model_types(8) == ['LHW', 'LHW-40', 'MH']
    assert 'FYZY' in catalog.bundled_model_types(14)
    assert {'CN-HP', 'HP'} <= set(catalog.bundled_model_types(6))
    assert 'F657' in catalog.bundled_model_types(2)
    assert catalog.bundled_command_list('LHW')['DeviceType'] == 8
    assert catalog.bundled_command_list('LHW', 1) is None  # wrong type
    assert catalog.bundled_command_list('NOPE') is None
    assert catalog.DEVICE_NAMES[8] == '空氣清淨機'


def test_command_list_order_cloud_then_hardcoded_then_catalog():
    c = core()
    cloud = [{'ModelType': 'LHW', 'JSON': [{'DeviceType': 8, 'list': [], 'Source': 'cloud'}]}]
    assert c._find_command_list(cloud, {'ModelType': 'LHW', 'DeviceType': 8})['Source'] == 'cloud'
    assert c._find_command_list([], {'ModelType': 'LHW', 'DeviceType': 8})['Source'] == 'catalog'
    assert c._find_command_list([], {'ModelType': 'UJ', 'DeviceType': 1}) is UJ_COMMAND_LIST
    assert c._find_command_list([], {'ModelType': 'NOPE', 'DeviceType': 8}) is None


def test_purifier_features_from_catalog():
    got = keys(feat.available_features(8, None, catalog.bundled_command_list('LHW')))
    assert got == {('power', 'switch'), ('fan_speed', 'select'), ('nanoe', 'switch'),
                   ('pm25', 'sensor'), ('pm25_level', 'sensor'),
                   ('odor_level', 'sensor'), ('off_timer', 'number')}


def test_purifier_reads_and_writes_on_the_lan():
    a, module = appliance('LHW', {0x00: 1, 0x01: 3, 0x07: 0, 0x50: 12, 0x51: 1, 0x52: 2, 0x53: 0})
    assert asyncio.run(a.async_update())
    assert a.get_feature_value(a.get_feature('power')) is True
    assert a.get_feature_value(a.get_feature('pm25')) == 12
    fan = a.get_feature('fan_speed')
    assert a.get_feature_options(fan) == [(0, 'auto'), (2, 'low'), (3, 'medium'), (4, 'high')]
    assert a.get_feature_value(fan) == 3
    assert asyncio.run(a.async_set_feature('power', False))
    assert module.writes[-1] == (8, 0x00, 0)
    assert asyncio.run(a.async_set_feature(fan, 4))
    assert module.writes[-1] == (8, 0x01, 4)


def test_erv_features_and_two_filter_buttons():
    command_list = catalog.bundled_command_list('FYZY')
    got = keys(feat.available_features(14, None, command_list))
    assert ('filter_clean_reset', 'button') in got and ('filter_replace_reset', 'button') in got
    assert ('ventilation_mode', 'select') in got and ('filter_clean_remaining', 'sensor') in got
    a, module = appliance('FYZY', {0x00: 1, 0x0F: 1, 0x15: 2, 0x53: 120, 0x54: 2000, 0x55: 1, 0x56: 0})
    assert asyncio.run(a.async_update())
    assert a.get_feature_value(a.get_feature('error_code')) == 'EA馬達異常'
    assert a.get_feature_value(a.get_feature('filter_replace_remaining')) == 2000
    assert a.get_feature_options(a.get_feature('filter_replace_cycle')) == [
        (0, 'cycle_120'), (1, 'cycle_150'), (2, 'cycle_180')]
    assert asyncio.run(a.async_set_feature('filter_replace_reset'))
    assert module.writes[-1] == (14, 0x52, 1)
    assert asyncio.run(a.async_set_feature('filter_clean_reset'))
    assert module.writes[-1] == (14, 0x52, 0)


def test_dryer_enum_sensors_and_energy():
    a, _ = appliance('HP', {0x00: 1, 0x01: 2, 0x02: 1, 0x03: 0, 0x05: 75, 0x06: 1,
                            0x08: 2, 0x09: 55, 0x0A: 0xFFFF, 0x0F: 321})
    assert asyncio.run(a.async_update())
    assert a.get_feature_value(a.get_feature('run_state')) == 'running'
    assert a.get_feature_value(a.get_feature('remaining_time')) == 75
    assert a.get_feature_value(a.get_feature('error_code')) is None
    energy = a.get_feature('energy_total')
    assert a.get_feature_value(energy) == 321
    assert energy.extra['state_class'] == 'total_increasing'
    assert feat.enum_states(a.get_feature('run_state')) == ['stopped', 'paused', 'running']


def test_washer_is_read_only_and_uses_model_labels():
    command_list = catalog.bundled_command_list('KBS')
    got = keys(feat.available_features(3, None, command_list))
    assert all(platform == 'sensor' for _, platform in got)
    a, module = appliance('KBS', {0x50: 2, 0x54: 6, 0x55: 16, 0x13: 42, 0x15: 0, 0x19: 0})
    assert asyncio.run(a.async_update())
    assert a.get_feature_value(a.get_feature('run_state')) == 'running'
    assert a.get_feature_value(a.get_feature('stage')) == '冷風乾燥'
    assert a.get_feature_value(a.get_feature('course')) == '夜靜行程'
    assert a.get_feature_value(a.get_feature('remaining_time')) == 42
    assert feat.enum_states(a.get_feature('run_state')) == [
        'standby', 'running', 'scheduled', 'finished']
    # LX128B reports the remaining time on 0x41 instead.
    lx = keys(feat.available_features(3, None, catalog.bundled_command_list('LX128B')))
    assert ('remaining_time', 'sensor') in lx


def test_fridge_features():
    a, module = appliance('F657', {0x00: 2, 0x01: 4, 0x57: 6, 0x0C: 1, 0x50: 0,
                                   0x52: 0, 0x53: 1, 0x56: 3, 0x5A: 2, 0x5B: 0, 0x5C: 1})
    assert asyncio.run(a.async_update())
    assert a.get_feature_value(a.get_feature('freezer_setting')) == 2
    assert dict(a.get_feature_options(a.get_feature('partial_freeze_setting')))[6] == 'ice_temperature'
    assert a.get_feature_value(a.get_feature('winter_mode')) == 'available'
    assert a.get_feature_value(a.get_feature('defrosting')) is False
    assert a.get_feature_value(a.get_feature('eco')) is True
    assert asyncio.run(a.async_set_feature('quick_ice', False))
    assert module.writes[-1] == (2, 0x53, 0)


def test_ac_and_dehumidifier_cloud_lists_unchanged():
    got = keys(feat.available_features(1, None, UJ_COMMAND_LIST))
    assert ('filter_alert', 'binary_sensor') not in got
