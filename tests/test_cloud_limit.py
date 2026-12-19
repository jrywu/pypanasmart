"""The cloud status limit holds in every case: plain cloud polling, a
refresh right after a command, and a LAN module that stopped answering."""
import asyncio
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

import importlib  # noqa: E402
core_mod = importlib.import_module('pypanasmart.core')
from pypanasmart.core import core, UJ_COMMAND_LIST  # noqa: E402
from pypanasmart.local import LocalError  # noqa: E402
from pypanasmart.PanasonicAppliance import PanasonicAppliance  # noqa: E402

DEVICE = {'DeviceID': 1, 'DeviceType': 1, 'NickName': 'AC', 'GWID': '02A0B0000009',
          'auth': 'x', 'ModelType': 'UJ', 'Model': 'CS-UJ', 'AreaID': 1}


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def cloud_core(monkeypatch, clock):
    c = core()
    c.request_spacing = 0
    c.headers = {}
    c.CPToken = 't'
    calls = []

    async def token():
        return True

    async def fetch(method, endpoint, headers=None, data=None, retries=0):
        calls.append((method, endpoint))
        if method == 'POST':
            info = [{'CommandType': item['CommandType'], 'status': '1'}
                    for item in data[0]['CommandTypes']]
            return {'status': 'success', 'devices': [{'Info': info}]}
        return {'status': 'success'}
    c.check_access_token = token
    c.fetch = fetch
    monkeypatch.setattr(core_mod.time, 'monotonic', clock)
    return c, calls


def test_cloud_status_once_per_window(monkeypatch):
    clock = Clock()
    c, calls = cloud_core(monkeypatch, clock)
    run = asyncio.run
    assert run(c.device_status(DEVICE, [0, 1, 4]))
    clock.t += 5   # same poll: a second request is allowed
    assert run(c.device_status(DEVICE, [0x21, 3]))
    assert len(calls) == 2
    clock.t += 60  # next poll inside the window: cached values, no request
    info = run(c.device_status(DEVICE, [0, 1, 4]))
    assert [i['status'] for i in info] == ['1', '1', '1'] and len(calls) == 2
    assert run(c.device_status(DEVICE, [0x0F])) is None and len(calls) == 2
    assert c.cloud_status_throttled(DEVICE)
    clock.t += 300  # window over
    assert run(c.device_status(DEVICE, [0, 1, 4])) and len(calls) == 3


def test_refresh_after_a_command_uses_the_written_value(monkeypatch):
    clock = Clock()
    c, calls = cloud_core(monkeypatch, clock)
    asyncio.run(c.device_status(DEVICE, [0, 1, 3]))
    clock.t += 100
    assert asyncio.run(c.device_control(DEVICE, 3, 26))   # a command still goes out
    info = asyncio.run(c.device_status(DEVICE, [0, 1, 3]))
    assert info[2]['status'] == '26'
    assert [m for m, _ in calls] == ['POST', 'GET']     # no extra status read


def test_dead_module_does_not_bypass_the_limit(monkeypatch):
    clock = Clock()
    c, calls = cloud_core(monkeypatch, clock)

    class Dead:
        host, failures = 'x', 3

        async def read_all(self, max_age=2.0):
            raise LocalError('no answer')

        async def write(self, *a, **k):
            raise LocalError('no answer')

        async def register(self):
            raise LocalError('no answer')
    c.local_modules[DEVICE['GWID']] = Dead()
    a = PanasonicAppliance(dict(DEVICE, CommandList=UJ_COMMAND_LIST), c)
    for _ in range(10):          # ten 30-second LAN polls
        asyncio.run(a.async_update(force=True))
        clock.t += 30
    posts = [e for m, e in calls if m == 'POST']
    assert len(posts) <= 4       # one poll's requests, not one per LAN poll


def test_failed_power_log_is_not_retried_every_poll(monkeypatch):
    c = core()
    a = PanasonicAppliance(dict(DEVICE, CommandList=UJ_COMMAND_LIST), c)
    a.area_id = 1
    asks = []

    async def power_log(unit='hour', from_date=None, max_num=24):
        asks.append(from_date)
        return None
    a.get_power_log = power_log
    t0 = datetime.datetime(2026, 12, 19, 12, 0)
    asyncio.run(a.async_update_energy(t0))
    n = len(asks)
    asyncio.run(a.async_update_energy(t0 + datetime.timedelta(seconds=30), force_cloud=True))
    assert len(asks) == n
    asyncio.run(a.async_update_energy(t0 + datetime.timedelta(seconds=301)))
    assert len(asks) > n
