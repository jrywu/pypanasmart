"""Exercise cloud login and discovery with synthetic HTTP replies."""
import asyncio
import datetime
import json
import logging
import os
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from pypanasmart import AuthError, CannotConnect, PanaSmart
from pypanasmart.core import _remove_rejected_cache, _write_cache

TOKEN = {"CPToken": "private-token", "ExpireTime": "20991231235959"}
DENIED = {"State": "fail", "StateMsg": "密碼錯誤"}
GW = {"GWID": "unit", "Auth": "private-auth", "AreaID": 1, "NickName": "Office",
      "Model": "AC", "DeviceType": 1, "ModelType": "UJ", "Devices": [{"DeviceID": 1}]}
LIST = {"State": "success", "GwList": [GW]}


def reply(body, status=200):
    decode = AsyncMock(side_effect=body) if isinstance(body, Exception) else AsyncMock(return_value=body)
    return SimpleNamespace(status=status, json=decode)


def session(*replies):
    return SimpleNamespace(closed=False, request=AsyncMock(side_effect=replies))


def login(api, http, user="private-user"):
    api.core.request_spacing = 0
    return asyncio.run(api.async_login(user, "private-password", http))


def methods(http):
    calls = http.request.await_args_list
    assert all(call.kwargs["allow_redirects"] is False for call in calls)
    return [call.kwargs["method"] for call in calls]


@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("status,body,error", [
    (417, DENIED, AuthError), (200, DENIED, AuthError),
    (417, ValueError("private-body"), CannotConnect),
    (200, ValueError("private-body"), CannotConnect),
    (200, {"StateMsg": "private-unknown"}, CannotConnect),
    (200, {"StateMsg": "wrong password, account locked"}, CannotConnect),
    (200, dict(TOKEN, State="fail"), CannotConnect),
    (200, dict(TOKEN, ExpireTime="20991131235959"), CannotConnect),
    (200, dict(TOKEN, CPToken=[]), CannotConnect),
    (417, TOKEN, CannotConnect), (302, None, CannotConnect),
    (429, None, CannotConnect), (500, None, CannotConnect),
])
def test_one_submission(tmp_path, caplog, status, body, error, cached):
    caplog.set_level(logging.DEBUG)
    path = tmp_path / "entry"
    replies = []
    if cached:
        path.write_text(json.dumps(TOKEN))
        replies.append(reply(ValueError("private-body"), 417))
    http = session(*replies, reply(body, status))
    api = PanaSmart(debug=True, token_path=path)
    with pytest.raises(error):
        login(api, http)
    assert methods(http) == (["GET", "POST"] if cached else ["POST"])
    assert not api.core.valid_token and not api.core.appliances
    assert not path.exists()
    assert "private-" not in caplog.text


def test_slow_initial_discovery_never_repeats_login(monkeypatch):
    class Clock(datetime.datetime):
        delay = datetime.timedelta()

        @classmethod
        def now(cls, tz=None):
            return super().now(tz) + cls.delay

    monkeypatch.setattr(datetime, "datetime", Clock)

    async def request(method, **kwargs):
        if method == "POST":
            return reply(TOKEN)
        if not Clock.delay:
            Clock.delay = datetime.timedelta(seconds=61)
            raise TimeoutError
        return reply(ValueError(), 417)

    http = session()
    http.request.side_effect = request
    api = PanaSmart()
    with pytest.raises(CannotConnect):
        login(api, http)
    assert methods(http) == ["POST", "GET", "GET"]
    assert not api.appliances and not api.core.devices


def test_discovery_retry_and_recovery(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    path = tmp_path / "entry"
    api = PanaSmart(token_path=path)
    http = session(reply(TOKEN), TimeoutError("private-timeout"), reply(LIST))
    assert login(api, http)[0].get_gwid() == "unit"
    assert methods(http) == ["POST", "GET", "GET"]
    http = session(reply(ValueError("private-body"), 417),
                   reply(dict(TOKEN, CPToken="private-new")), reply(LIST))
    assert login(api, http)[0].get_gwid() == "unit"
    assert methods(http) == ["GET", "POST", "GET"]
    assert json.loads(path.read_text())["CPToken"] == "private-new"
    assert "private-" not in caplog.text


@pytest.mark.parametrize("body,status", [
    (LIST, 307), (None, 200), ([], 200), (ValueError(), 200),
    ({"State": "success"}, 200), (dict(LIST, GwList=[GW, {}]), 200),
    (dict(LIST, GwList=[dict(GW, Devices=[{}])]), 200),
    (dict(LIST, GwList=[dict(GW, Auth=None)]), 200),
    (dict(LIST, CommandList=[{"ModelType": "UJ", "JSON": [{}]}]), 200),
])
def test_invalid_discovery(body, status):
    api = PanaSmart()
    http = session(reply(TOKEN), reply(body, status))
    with pytest.raises(CannotConnect):
        login(api, http)
    assert methods(http) == ["POST", "GET"]
    assert not api.core.appliances and not api.core.devices


def test_reused_client(tmp_path):
    path = tmp_path / "first"
    api = PanaSmart(token_path=path)
    login(api, session(reply(TOKEN), reply(LIST)))
    api.all_appliances = api.appliances
    api.core.status_cache["unit"] = {}
    second = dict(LIST, GwList=[dict(GW, GWID="second")])
    assert [a.get_gwid() for a in login(api, session(reply(TOKEN), reply(second)), "other")] == ["second"]
    assert not api.core.status_cache and not hasattr(api, "all_appliances")
    with pytest.raises(AuthError):
        login(api, session(reply(DENIED)), "third")
    assert not api.appliances and not api.core.devices and not api.core.CPToken
    assert json.loads(path.read_text()) == TOKEN


@pytest.mark.parametrize("data", [b"{", b"\xff", b"null", b"[]", b'{"CPToken":"x"}',
                                  b'{"CPToken":"x","ExpireTime":"20991231246000"}'])
def test_bad_cache_is_a_miss(tmp_path, data):
    path = tmp_path / "entry"
    path.write_bytes(data)
    http = session(reply(dict(TOKEN, Extra="private-extra")), reply(LIST))
    login(PanaSmart(token_path=path), http)
    assert methods(http) == ["POST", "GET"]
    assert json.loads(path.read_text()) == TOKEN
    assert path.stat().st_mode & 0o777 == 0o600


def test_atomic_write_and_stale_removal(tmp_path, monkeypatch):
    path = tmp_path / "entry"
    path.write_text(json.dumps(TOKEN))
    def interrupted(source, target):
        assert os.stat(source).st_mode & 0o777 == 0o600
        raise OSError
    with monkeypatch.context() as mp:
        mp.setattr(os, "replace", interrupted)
        _write_cache(path, "new", TOKEN["ExpireTime"])
    assert json.loads(path.read_text()) == TOKEN and list(tmp_path.iterdir()) == [path]
    _write_cache(path, "new", TOKEN["ExpireTime"])
    _remove_rejected_cache(path, TOKEN["CPToken"])
    assert json.loads(path.read_text())["CPToken"] == "new"


def test_file_and_catalog_work_runs_in_executor(tmp_path, monkeypatch):
    from pypanasmart import catalog
    path = tmp_path / "entry"
    path.write_text(json.dumps(TOKEN))
    main = threading.get_ident()
    seen = []
    def guard(original):
        def checked(*args, **kwargs):
            assert threading.get_ident() != main
            seen.append(original.__name__)
            return original(*args, **kwargs)
        return checked
    monkeypatch.setattr(os.path, "isfile", guard(os.path.isfile))
    monkeypatch.setattr(json, "load", guard(json.load))
    monkeypatch.setattr(catalog, "bundled_command_list", guard(catalog.bundled_command_list))
    unknown = dict(LIST, GwList=[dict(GW, ModelType="unknown")])
    login(PanaSmart(token_path=path), session(reply(unknown)))
    assert {"isfile", "load", "bundled_command_list"} <= set(seen)


def test_unreadable_cache_and_changed_password(tmp_path, monkeypatch):
    path = tmp_path / "entry"
    path.write_text(json.dumps(TOKEN))
    api = PanaSmart(token_path=path)
    with monkeypatch.context() as mp:
        def unreadable(*args, **kwargs):
            raise PermissionError
        mp.setattr(json, "load", unreadable)
        http = session(reply(TOKEN), reply(LIST))
        login(api, http)
        assert methods(http) == ["POST", "GET"]
    saved = path.read_bytes()
    def rejected(method, **kwargs):
        return reply(DENIED if method == "POST" else LIST)

    for _ in range(2):
        http = session()
        http.request.side_effect = rejected
        with pytest.raises(AuthError):
            asyncio.run(api.async_login("private-user", "changed", http))
        assert methods(http) == ["POST"] and path.read_bytes() == saved
        assert api.core.CPToken is None and not api.core.valid_token
        assert not api.core.token_from_file and not api.core.devices
        assert not api.core.appliances and api.appliances is None

    http = session(reply(dict(TOKEN, CPToken="replacement")), reply(LIST))
    asyncio.run(api.async_login("private-user", "changed", http))
    assert methods(http) == ["POST", "GET"]
    http = session(reply(LIST))
    asyncio.run(api.async_login("private-user", "changed", http))
    assert methods(http) == ["GET"]
    assert http.request.await_args.kwargs["headers"]["CPToken"] == "replacement"
