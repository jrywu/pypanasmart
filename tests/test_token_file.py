"""The saved CPToken is read without blocking the event loop."""
import asyncio
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

from pypanasmart.core import core  # noqa: E402


def test_saved_token_is_loaded(tmp_path):
    path = tmp_path / 'cptoken.json'
    path.write_text(json.dumps({
        'CPToken': 'abc', 'RefreshToken': 'r', 'MVersion': 1,
        'ExpireTime': '20991231235959'}))
    c = core(token_path=str(path))
    checked = []

    async def check_access_token():
        checked.append(True)
        return True

    async def discover_devices():
        return ['x']

    c.check_access_token = check_access_token
    c.discover_devices = discover_devices
    assert asyncio.run(c.init('u', 'p')) == ['x']
    assert c.CPToken == 'abc'
    assert c.token_from_file
    assert checked
