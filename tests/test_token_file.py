"""Test login with and without a token file."""
import asyncio
import json
import pathlib
import sys
from unittest.mock import AsyncMock

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

from pypanasmart.core import core  # noqa: E402


def test_default_login_ignores_shared_token(tmp_path, monkeypatch):
    monkeypatch.setattr('tempfile.gettempdir', lambda: str(tmp_path))
    path = tmp_path / 'cptoken.json'
    old = json.dumps({'CPToken': 'old', 'ExpireTime': '20991231235959'})
    path.write_text(old)
    c = core()
    c.fetch = AsyncMock(return_value={'CPToken': 'new', 'ExpireTime': '20991231235959'})
    c.discover_devices = AsyncMock(return_value=[])

    asyncio.run(c.init('second', 'password'))
    assert c.fetch.await_args.kwargs['data']['MemId'] == 'second'
    assert c.CPToken == 'new'
    assert not c.token_from_file
    assert path.read_text() == old


def test_explicit_cache_is_created(tmp_path):
    path = tmp_path / 'account.json'
    c = core(token_path=path)
    c.fetch = AsyncMock(return_value={'CPToken': 'new', 'ExpireTime': '20991231235959'})
    c.discover_devices = AsyncMock(return_value=[])

    asyncio.run(c.init('u', 'p'))
    assert json.loads(path.read_text())['CPToken'] == 'new'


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

    c.check_access_token = check_access_token
    c.fetch = AsyncMock(return_value={'State': 'success', 'GwList': [{
        'GWID': 'x', 'Auth': 'a', 'AreaID': 1, 'NickName': 'Office',
        'Model': 'AC', 'DeviceType': 1, 'ModelType': 'UJ', 'Devices': [{'DeviceID': 1}],
    }]})
    assert [a.get_gwid() for a in asyncio.run(c.init('u', 'p'))] == ['x']
    c.fetch.assert_awaited_once()
    assert c.fetch.await_args.kwargs['method'] == 'GET'
    assert c.fetch.await_args.kwargs['headers']['CPToken'] == 'abc'
    assert c.CPToken == 'abc'
    assert c.token_from_file
    assert checked
