from aiohttp import ClientSession
from http import HTTPStatus
from typing import Literal
import asyncio
import tempfile
import threading
import datetime
import os
import json
import time
import logging
from .PanasonicAppliance import PanasonicAppliance
from .local import LocalModule, LocalError
from . import catalog

# Codes the appliance code asks for but never reads; a module may not report them.
LOCAL_OPTIONAL_CODES = (0x50,)

_LOGGER = logging.getLogger(__name__)

PANASMARTHOST = 'ems2.panasonic.com.tw'
USERAGENT = '(Mozilla/5.0 (iPhone; CPU iPhone OS 17_7_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1)'

UJ_COMMAND_LIST = {
	 "DeviceType":1,
	 "DeviceName":"冷氣機",
	 "ModelType":"UJ",
	 "ProtocalType":"SAA",
	 "ProtocalVersion":"4",
	 "Timestamp":"20250830142000",
	 "list":
      [
       {"CommandType":"0x00","CommandName":"電源","ParameterType":"enum","ParameterUnit":"","Parameters":[["停止",0],["運轉",1]]},
       {"CommandType":"0x01","CommandName":"運轉","ParameterType":"enum","ParameterUnit":"","Parameters":[['冷氣', 0], ['除濕', 1], ['清淨', 2], ['自動', 3], ['暖氣', 4]]},
	   {"CommandType":"0x03","CommandName":"溫度設定","ParameterType":"range","ParameterUnit":"度","Parameters":[["Min",16],["Max",30]]},
       {"CommandType":"0x02","CommandName":"風量設定","ParameterType":"rangeA","ParameterUnit":"","Parameters":[["Auto",0],["Min",1],["Max",5]]},
       {"CommandType":"0x08","CommandName":"nanoeX","ParameterType":"enum","ParameterUnit":"","Parameters":[["關閉",0],["開啟",1]]},
       {"CommandType":"0x0b","CommandName":"時間到開","ParameterType":"range","ParameterUnit":"分","Parameters":[["Min",0],["Max",1440]]},
       {"CommandType":"0x0c","CommandName":"時間到關","ParameterType":"range","ParameterUnit":"分","Parameters":[["Min",0],["Max",1440]]},
       {"CommandType":"0x0f","CommandName":"上下風向設定","ParameterType":"rangeA","ParameterUnit":"","Parameters":[["Auto",0],["Min",1],["Max",5]]},
       {"CommandType":"0x1b","CommandName":"ECONAVI","ParameterType":"enum","ParameterUnit":"","Parameters":[["關閉",0],["開啟",1]]},
       {"CommandType":"0x1e","CommandName":"操作提示音","ParameterType":"enum","ParameterUnit":"","Parameters":[["關閉",1],["開啟",0]]}
      ]
	}

DEHUMIDIFIER_COMMAND_LIST = {
    "DeviceType": 4,
    "DeviceName": "除濕機",
    "ModelType": "NNW-L",
    "ProtocalType": "SAANET",
    "ProtocalVersion": "4",
    "Timestamp": "20260509174000",
    "list": [
        {"CommandType": "0x00", "CommandName": "電源", "ParameterType": "enum", "ParameterUnit": "", "Parameters": [["停止", 0], ["運轉", 1]]},
        {"CommandType": "0x01", "CommandName": "功能選擇", "ParameterType": "enum", "ParameterUnit": "", "Parameters": [["連續除濕", 0], ["乾燥防霉（待機）", 1], ["送風模式", 3], ["衣物乾燥", 4], ["濕度設定", 6], ["智慧節能", 9], ["快速除濕", 10], ["靜音除濕", 11]]},
        {"CommandType": "0x04", "CommandName": "濕度設定", "ParameterType": "enum", "ParameterUnit": "", "Parameters": [["40%", 0], ["45%", 1], ["50%", 2], ["55%", 3], ["60%", 4], ["65%", 5], ["70%", 6]]},
        {"CommandType": "0x0E", "CommandName": "風量", "ParameterType": "enum", "ParameterUnit": "", "Parameters": [["自動", 0], ["弱", 1], ["中", 2], ["強", 3]]},
        {"CommandType": "0x09", "CommandName": "風向", "ParameterType": "enum", "ParameterUnit": "", "Parameters": [["固定", 0], ["自動", 3]]},
        {"CommandType": "0x18", "CommandName": "操作提示音", "ParameterType": "enum", "ParameterUnit": "", "Parameters": [["開啟", 0], ["關閉", 1]]},
        {"CommandType": "0x02", "CommandName": "時間到關", "ParameterType": "range", "ParameterUnit": "小時", "Parameters": [["Min", 0], ["Max", 12]]},
        {"CommandType": "0x55", "CommandName": "時間到開", "ParameterType": "range", "ParameterUnit": "小時", "Parameters": [["Min", 0], ["Max", 12]]},
        {"CommandType": "0x0D", "CommandName": "nanoeX", "ParameterType": "enum", "ParameterUnit": "", "Parameters": [["關閉", 0], ["開啟", 1]]},
    ],
}

HARDCODED_COMMAND_LISTS = {
    "UJ": UJ_COMMAND_LIST,
    "NNW-L": DEHUMIDIFIER_COMMAND_LIST,
}

FETCH_TIMEOUT = 20
# Seconds to wait after a failed login before the next login attempt.
LOGIN_RETRY_BACKOFF = 60
# Seconds to send no requests after the server replies HTTP 429.
RATE_LIMIT_COOLDOWN = 60
# Minimum seconds between the starts of two requests, to stay below the server rate limit.
REQUEST_SPACING = 1
# Each device's status is read from the cloud at most once per
# CLOUD_STATUS_INTERVAL seconds, whatever asks (a poll, a refresh after a
# command, a module on the LAN that stopped answering). One poll makes a few
# status requests, so those within CLOUD_STATUS_BURST seconds of the first
# count as the same poll. In between, the last known values are returned.
CLOUD_STATUS_INTERVAL = 300
CLOUD_STATUS_BURST = 30

LOGIN_ENDPOINT = '/api/Userlogin1'
DISCOVER_ENDPOINT = '/api/UserGetRegisteredGWList2'
DEVICE_INFO_ENDPOINT = '/api/DeviceGetInfo'
USER_INFO_ENDPOINT = '/api/UserGetInfo'
DEVICE_COMMAND_ENDPOINT = '/api/DeviceSetCommand'
POWER_LOG_ENDPOINT = '/api/PowerGetCTAreaLog'

COMMAND_FAIL = '\u7121\u6cd5\u900f\u904eCommandId\u53d6\u5f97Commmand' #無法透過CommandId取得Commmand
TOKEN_REJECTED_MESSAGES = (
    '\u6b64CPToken\u5df2\u7d93\u903e\u6642', #此CPToken已經逾時
    '\u7121\u6cd5\u4f9d\u64da\u60a8\u7684CPToken,auth\u53d6\u5f97\u76f8\u95dc\u8cc7\u6599', #無法依據您的CPToken,auth取得相關資料
)
# Serialize file mutations in worker threads, including compare-and-delete.
_cache_lock = threading.Lock()


def _read_cache(path):
    try:
        if not os.path.isfile(path) or os.path.islink(path):
            return None
        with open(path, encoding='utf-8') as stream:
            return json.load(stream)
    except (OSError, ValueError, RecursionError):
        return None


def _write_cache(path, token, expiry):
    try:
        with _cache_lock:
            directory = os.path.dirname(os.path.abspath(path))
            fd, temporary = tempfile.mkstemp(dir=directory)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                    json.dump({'CPToken': token, 'ExpireTime': expiry}, stream)
                os.replace(temporary, path)
            finally:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass
    except OSError:
        _LOGGER.warning("Could not save the login token.")


def _remove_rejected_cache(path, rejected):
    with _cache_lock:
        cached = _read_cache(path)
        if isinstance(cached, dict) and cached.get('CPToken') == rejected:
            try:
                os.remove(path)
            except OSError:
                _LOGGER.warning("Could not remove the rejected token.")


def _expiry(reply):
    """Check the token fields before changing client state."""
    if not isinstance(reply, dict) or reply.get('State', 'success') != 'success':
        return None
    token = reply.get('CPToken')
    if not isinstance(token, str) or not token or not token.isascii() or not token.isprintable() or ' ' in token:
        return None
    value = reply.get('ExpireTime')
    if not isinstance(value, str) or len(value) != 14 or not value.isascii() or not value.isdigit():
        return None
    try:
        expiry = datetime.datetime(int(value[:4]), *(int(value[i:i + 2]) for i in range(4, 14, 2)))
    except ValueError:
        return None
    if (expiry - datetime.datetime.now()).total_seconds() <= 60:
        return None
    return expiry


def _denied(reply):
    if not isinstance(reply, dict) or reply.get('State') not in (None, 'fail'):
        return False
    message = reply.get('StateMsg')
    return (reply.get('CPToken') in (None, '') and isinstance(message, str)
            and message.strip().casefold().rstrip('。.!！') in (
                '密碼錯誤', '密碼不正確', '密碼有誤', '帳號或密碼錯誤',
                'invalid credentials', 'invalid password', 'incorrect password', 'wrong password'))


class core:
    def __init__(self, debug=False, token_path=None):
        self.debug = debug
        self.area_list = []
        self.valid_token = False
        self.last_login_error = None
        # False: the cloud lists devices only; status and control stay on the LAN.
        self.cloud_control = True
        self.login_retries = 0
        self.last_login_failure = None
        self.last_login_success = None
        self.rate_limited_until = None
        self.request_spacing = REQUEST_SPACING
        self.last_request_time = None
        self.request_lock = asyncio.Lock()
        self.cloud_status_interval = CLOUD_STATUS_INTERVAL
        self.cloud_status_burst = CLOUD_STATUS_BURST
        self._cloud_poll_start = {}   # device key -> monotonic time
        self.status_cache = {}        # device key -> {code: status string}
        self.login_lock = asyncio.Lock()
        self.CPToken = None
        self.token_from_file = False
        self.cptoken_path = token_path
        self._cache_owner = None
        self._require_fresh_login = False
        self._owns_session = False
        self.session = None
        self.devices = []
        # Cloud devices with no command list, waiting for REGISTER.
        self.unlisted_devices = []
        self.appliances = []
        self.lastcall = None
        self.exp = 0
        # GWID -> LocalModule. Empty unless set_local_host() is called, so the
        # cloud-only behaviour is unchanged by default.
        self.local_modules = {}

    def _find_command_list(self, model_command_list, dev):
        """Find the best command list for a discovered device."""
        model_command_list = model_command_list or []
        dev_model_type = dev.get('ModelType')
        dev_device_type = dev.get('DeviceType')

        for model in model_command_list:
            if model.get('ModelType') == dev_model_type and model.get('JSON'):
                if not isinstance(model['JSON'], list) or not isinstance(model['JSON'][0], dict):
                    raise ValueError
                return model['JSON'][0]

        return (HARDCODED_COMMAND_LISTS.get(dev_model_type)
                or catalog.bundled_command_list(dev_model_type, dev_device_type))

    def _set_token(self, reply, expiry, *, cached):
        self.CPToken = reply['CPToken']
        self.expireTime = reply['ExpireTime']
        self.exp = expiry
        self.refreshToken = reply.get('RefreshToken')
        self.MVersion = reply.get('MVersion')
        self.token_from_file = cached
        self.valid_token = True
        self.lastcall = datetime.datetime.now()

    async def init(self, username, password, session=None, host=PANASMARTHOST, retries=3):
        """Async initialization to setup connection to Panasonic SMART server."""
        if getattr(self, 'password', password) != password:
            # A rejected password can be submitted again on the same client.
            self._require_fresh_login = True
        if self._owns_session and self.session is not session:
            await self.session.close()
            self._owns_session = False
        if self.cptoken_path:
            if self._cache_owner is None:
                self._cache_owner = (host, username)
            elif self._cache_owner != (host, username):
                # Never reuse or overwrite a different account's file.
                self.cptoken_path = None
        self.valid_token = self.token_from_file = False
        self.CPToken = self.refreshToken = self.expireTime = self.MVersion = None
        self.last_login_error = self.last_login_success = self.last_login_failure = None
        self.login_retries = self.exp = 0
        self.lastcall = None
        self.devices, self.unlisted_devices, self.appliances, self.area_list = [], [], [], []
        self.local_modules, self._cloud_poll_start, self.status_cache = {}, {}, {}
        self.username = username
        self.password = password
        self.host = host
        self.session = session
        self.headers = {
            'Pragma': 'no-cache',
            'Cache-Control': 'no-cache',
            'Expires': '-1',
            'auth': '',
            'CPToken': '',
            'Content-Type': 'application/json',
            'Charset': 'utf-8',
            'User-Agent': USERAGENT,
            'Host': self.host,
            'Connection': 'Keep-Alive'
        }
            
        cached = None
        if self.cptoken_path and not self._require_fresh_login:
            cached = await asyncio.to_thread(_read_cache, self.cptoken_path)
        expiry = _expiry(cached)
        if expiry is not None:
            self._set_token(cached, expiry, cached=True)
        elif not await self.get_access_token():
            return None

        # Only discovery may retry. Never restart the login sequence here.
        return await self.discover_devices(retries=retries, initial=True)

    async def get_access_token(self):
        """Get access token with username and password registered in SMART app."""
        if self.debug: _LOGGER.debug('get_access_token()')
        if self.username == '' or self.password == '':
            _LOGGER.error("Please specify username and password.")
            self.valid_token = False
            return False
        
        headers = self.headers.copy()
        del headers['CPToken']
        del headers['auth']
        
        payload = {
            'AppToken': 'D8CBFF4C-2824-4342-B22D-189166FEF503',
            'MemId': self.username,
            'PW': self.password}
        
        response_json = await self.fetch(method='POST', endpoint=LOGIN_ENDPOINT, headers=headers, data=payload, retries=0)
        expiry = _expiry(response_json)
        if expiry is None:
            self.CPToken = self.refreshToken = self.expireTime = self.MVersion = None
            self.valid_token = self.token_from_file = False
            self.last_login_error = 'auth' if _denied(response_json) else 'connect'
            self.login_retries += 1
            self.last_login_failure = datetime.datetime.now()
            _LOGGER.warning("Login failed.")
            return False

        self.last_login_error = None
        self._set_token(response_json, expiry, cached=False)
        self._require_fresh_login = False
        if self.cptoken_path:
            await asyncio.to_thread(_write_cache, self.cptoken_path, self.CPToken, self.expireTime)
        self.login_retries = 0
        self.last_login_failure = None
        self.last_login_success = datetime.datetime.now()
        self.valid_token = True
        return True

    async def check_access_token(self):
        """Check if the access token is expired and need to be refresh."""
        async with self.login_lock:
            _LOGGER.debug("Checking login token.")
            now = datetime.datetime.now()
            # CPToken expiring in 60 seconds or last call before 20mins
            if (not self.valid_token or (self.exp-now).total_seconds() < 60 or (now - self.lastcall).total_seconds() > 60*20):
                return await self._login_with_backoff()
            self.lastcall = now
            return True

    async def _renew_rejected_token(self, rejected_token):
        """Log in again after the server rejected rejected_token.
        Return True if a valid token is available.
        """
        async with self.login_lock:
            if self.valid_token and self.CPToken != rejected_token:
                # Another request already renewed the token.
                return True
            if (self.valid_token and self.last_login_success is not None
                    and (datetime.datetime.now() - self.last_login_success).total_seconds()
                    < LOGIN_RETRY_BACKOFF):
                # A fresh token was rejected; logging in again will not help.
                _LOGGER.warning("Skip login: the rejected CPToken is less than %s seconds old.",
                                LOGIN_RETRY_BACKOFF)
                return False
            if self.cptoken_path:
                await asyncio.to_thread(_remove_rejected_cache, self.cptoken_path, rejected_token)
            return await self._login_with_backoff()

    async def _login_with_backoff(self):
        """Log in unless the last login failed recently. Call with login_lock held."""
        self.valid_token = False
        now = datetime.datetime.now()
        if self.last_login_failure is not None:
            elapsed = (now - self.last_login_failure).total_seconds()
            if elapsed < LOGIN_RETRY_BACKOFF:
                _LOGGER.warning(
                    "Skip login: last login failed %.0f seconds ago.", elapsed)
                return False
        self.lastcall = now
        return await self.get_access_token()

    async def discover_devices(self, retries=3, *, initial=False):
        """Discover devices registered in SMART app."""
        _LOGGER.debug('discover_devices()')
        # Initial discovery can renew only a token loaded from disk. A slow
        # request must not turn a fresh login into a second password submission.
        if initial and not self.token_from_file:
            token_valid = self.valid_token
        else:
            token_valid = await self.check_access_token()
        if not token_valid:
            _LOGGER.error('No valid token.')
            return None
        
        headers = self.headers.copy()
        headers['CPToken'] = self.CPToken
        del headers['auth']

        response_json = await self.fetch(
            method='GET', endpoint=DISCOVER_ENDPOINT, headers=headers, retries=retries,
            retry_on_token_rejected=not initial or self.token_from_file)
        if not isinstance(response_json, dict) or response_json.get('State') != 'success':
            return None
        try:
            # A model lookup can read the bundled catalog on first use.
            parsed = await asyncio.to_thread(self._parse_devices, response_json)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
            _LOGGER.warning("Invalid appliance list.")
            return None
        self.devices, self.unlisted_devices, self.appliances, self.area_list = parsed
        return self.appliances

    def _parse_devices(self, reply):
        """Publish discovery results only after every gateway passes validation."""
        gateways = reply['GwList']
        models = reply.get('CommandList')
        if models is None:
            models = []
        if not isinstance(gateways, list) or not gateways or not isinstance(models, list):
            raise ValueError
        devices, unlisted, appliances, areas = [], [], [], []
        for gw in gateways:
            if not isinstance(gw, dict) or not isinstance(gw['Devices'], list) or not gw['Devices']:
                raise ValueError
            for key in ('GWID', 'Auth', 'ModelType', 'Model', 'NickName'):
                if not isinstance(gw[key], str) or not gw[key].strip():
                    raise ValueError
            if not isinstance(gw['AreaID'], (int, str)) or isinstance(gw['AreaID'], bool) or not str(gw['AreaID']).strip():
                raise ValueError
            if not str(gw['DeviceType']).isdigit():
                raise ValueError
            for item in gw['Devices']:
                if not isinstance(item, dict) or not str(item['DeviceID']).isdigit():
                    raise ValueError
                dev = dict(item, GWID=gw['GWID'], auth=gw['Auth'], AreaID=gw['AreaID'],
                           NickName=gw['NickName'], Model=gw['Model'], DeviceType=gw['DeviceType'],
                           ModelType=gw['ModelType'])
                dev['CommandList'] = self._find_command_list(models, dev)
                if dev['CommandList'] is None:
                    unlisted.append(dev)
                    continue
                commands = dev['CommandList']['list']
                if not isinstance(commands, list) or not commands:
                    raise ValueError
                devices.append(dev)
                appliances.append(PanasonicAppliance(dev, self, self.debug))
                if dev['AreaID'] not in areas:
                    areas.append(dev['AreaID'])
        return devices, unlisted, appliances, areas

    def set_local_host(self, gwid, host):
        """Use the module at host on the LAN for this GWID. host=None turns it off."""
        if host:
            self.local_modules[gwid] = LocalModule(host)
        else:
            self.local_modules.pop(gwid, None)

    def get_local_module(self, device):
        """The LocalModule for a device, or None."""
        return self.local_modules.get(device.get('GWID'))

    async def _local_status(self, device, commands):
        """Status from the module on the LAN, in the cloud's shape, or None."""
        module = self.get_local_module(device)
        if module is None:
            return None
        try:
            states = await module.read_all()
        except LocalError:
            _LOGGER.debug("Local read failed. Using the cloud.")
            return None
        missing = [c for c in commands if c not in states and c not in LOCAL_OPTIONAL_CODES]
        if missing and not self._local_only(device):
            # The appliance code parses every code it asks for, so a reply
            # without one would break it: let the cloud answer instead.
            _LOGGER.debug('%s: module lacks codes %s, using the cloud',
                          device.get('NickName'), ['0x%02X' % c for c in missing])
            return None
        info = []
        for command in commands:
            value = states.get(command)
            info.append({'CommandType': '{0:#0{1}x}'.format(command, 4),
                         'status': None if value is None else str(value)})
        return info

    def _local_only(self, device):
        """True when this device must never use the cloud."""
        return bool(device.get('LocalOnly')) or not self.cloud_control

    async def _local_control(self, device, command_type, value):
        """Send a command to the module on the LAN. True when it was accepted."""
        module = self.get_local_module(device)
        if module is None:
            return False
        try:
            return await module.write(int(device['DeviceType']), command_type, int(value))
        except (LocalError, ValueError):
            _LOGGER.debug("Local command failed. Using the cloud.")
            return False

    @staticmethod
    def _device_key(device):
        return f"{device.get('GWID')}.{device.get('DeviceID')}"

    def _remember(self, device, info):
        cache = self.status_cache.setdefault(self._device_key(device), {})
        for item in info or []:
            try:
                code = int(str(item.get('CommandType')), 16)
            except (TypeError, ValueError):
                continue
            if item.get('status') is not None:
                cache[code] = str(item['status'])

    def _cached_status(self, device, commands):
        """Last known values in the cloud's shape, or None if any is missing."""
        cache = self.status_cache.get(self._device_key(device), {})
        if not commands or any(c not in cache for c in commands):
            return None
        return [{'CommandType': '{0:#0{1}x}'.format(c, 4), 'status': cache[c]}
                for c in commands]

    def cloud_status_allowed(self, device, now=None):
        """True when a cloud status request for this device may go out now
        (starts a new poll window when the last one is old enough)."""
        now = time.monotonic() if now is None else now
        key = self._device_key(device)
        start = self._cloud_poll_start.get(key)
        if start is None or now - start >= self.cloud_status_interval:
            self._cloud_poll_start[key] = now
            return True
        return now - start < self.cloud_status_burst

    def cloud_status_throttled(self, device, now=None):
        """True while this device's cloud status reads are held back."""
        now = time.monotonic() if now is None else now
        start = self._cloud_poll_start.get(self._device_key(device))
        return (start is not None and self.cloud_status_burst <= now - start
                < self.cloud_status_interval)

    async def device_status(self, device, commands, retries=3):
        """Get device status."""
        _LOGGER.debug('device_status()')
        if commands:
            info = await self._local_status(device, commands)
            if info is not None:
                self._remember(device, info)
                return info
        if self._local_only(device):
            return None
        if commands and not self.cloud_status_allowed(device):
            cached = self._cached_status(device, commands)
            _LOGGER.debug('%s: cloud status held back (once per %s s); %s',
                          device.get('NickName'), self.cloud_status_interval,
                          'using last known values' if cached else 'no cached values')
            return cached
        token_valid = await self.check_access_token()
        if not token_valid or commands is None or len(commands) == 0:
            _LOGGER.error('No valid token or empty command list.')
            return None
        
        headers = self.headers.copy()
        headers['CPToken'] = self.CPToken
        headers['auth'] = device['auth']

        command_list = []
        for command in commands:
            command_list.append({'CommandType': '{0:#0{1}x}'.format(command, 4)})

        payload = [{'CommandTypes': command_list, 'DeviceID': int(device['DeviceID'])}]

        response_json = await self.fetch(method='POST', endpoint=DEVICE_INFO_ENDPOINT, headers=headers, data=payload, retries=0)
        if response_json is not None and isinstance(response_json, dict):
            if response_json.get('status')=='success':
                info = response_json.get('devices')[0].get('Info')
                self._remember(device, info)
                return info
            elif response_json.get('State')=='fail' and response_json.get('StateMsg') == COMMAND_FAIL:
                _LOGGER.debug(f'device_status() Server expectation error; command failed, return without retry')       
                return None    
        if retries == 0:
            # Finish all retries and got nothing.
            _LOGGER.error(f'device_status() failed. {retries} retries to go.')
            return None
        return await self.device_status(device, commands, retries=retries - 1)

    async def device_control(self, device, command_type, value, retries=3):
        """Send command to control the device."""
        if await self._local_control(device, command_type, value):
            self._remember_write(device, command_type, value)
            return True
        if self._local_only(device):
            return False
        token_valid = await self.check_access_token()
        if not token_valid:
            _LOGGER.error('device_control() No valid token.')
            return False

        headers = self.headers.copy()
        headers['CPToken'] = self.CPToken
        headers['auth'] = device['auth']

        endpoint = (DEVICE_COMMAND_ENDPOINT+
                    '?DeviceID=' + str(device['DeviceID']) +
                    '&commandType={0:#0{1}x}'.format(command_type+0x80, 4) +
                    '&Value=' + str(value))
        response_json = await self.fetch(method='GET', endpoint=endpoint, headers=headers, data=None, retries=retries)
        if not isinstance(response_json, dict):
            _LOGGER.error('No response to the device command.')
            return False
        ok = response_json.get('status') == 'success'
        if ok:
            self._remember_write(device, command_type, value)
        return ok

    def _remember_write(self, device, command_type, value):
        """An accepted command is the newest known value for its service,
        so a refresh right after it needs no cloud read."""
        try:
            self.status_cache.setdefault(self._device_key(device), {})[
                int(command_type)] = str(int(value))
        except (TypeError, ValueError):
            pass

    async def get_power_log(
            self, appliance, unit='hour', from_date=None, max_num=24,
            retries=3):
        """Get area power log buckets for an appliance."""
        _LOGGER.debug("get_power_log()")
        if unit not in ('hour', 'day', 'month'):
            raise ValueError(f"Unsupported power log unit: {unit}")
        token_valid = await self.check_access_token()
        if not token_valid:
            _LOGGER.error('No valid token.')
            return None
        headers = self.headers.copy()
        headers['CPToken']=self.CPToken
        headers['auth'] = appliance.auth

        if from_date is None:
            from_date = datetime.date.today()
        if isinstance(from_date, datetime.datetime):
            from_date = from_date.date()
        if isinstance(from_date, datetime.date):
            from_value = from_date.strftime('%Y/%m/%d')
        else:
            from_value = str(from_date)

        area_id = appliance.get_area_id()
        try:
            area_id = int(area_id)
        except (TypeError, ValueError):
            pass

        payload = {
            'gw_id': appliance.get_gwid(),
            'area_ids': [area_id],
            'from': from_value,
            'unit': unit,
            'max_num': max_num,
        }
        return await self.fetch(
            method='POST',
            endpoint=POWER_LOG_ENDPOINT,
            headers=headers,
            data=payload,
            retries=retries,
        )

    def _rate_limited(self):
        """Return True while the HTTP 429 cooldown is active."""
        return (self.rate_limited_until is not None
                and datetime.datetime.now() < self.rate_limited_until)

    async def _wait_for_request_slot(self):
        """Wait until request_spacing seconds passed since the last request start.
        Return False, without waiting, while the HTTP 429 cooldown is active.
        """
        async with self.request_lock:
            if self._rate_limited():
                return False
            if self.last_request_time is not None:
                wait = self.request_spacing - (time.monotonic() - self.last_request_time)
                if wait > 0:
                    await asyncio.sleep(wait)
            # A request sent before the wait can return HTTP 429 during the wait.
            if self._rate_limited():
                return False
            self.last_request_time = time.monotonic()
            return True

    async def fetch(self, method: Literal['GET', 'POST'], endpoint, headers, data=None, retries=3,
                    retry_on_token_rejected=True):
        """Generic fetch function to handle device control and logs."""
        if not await self._wait_for_request_slot():
            return None
        if endpoint == LOGIN_ENDPOINT:
            retries = 0
        try:
            if self.session is None or self.session.closed:
                self.session = ClientSession()
                self._owns_session = True
            _LOGGER.debug("fetch() sending cloud request")
            response = await self.session.request(
                method=method, url=f'https://{self.host}{endpoint}', headers=headers,
                data=json.dumps(data) if data is not None else None,
                timeout=FETCH_TIMEOUT, allow_redirects=False)
        except Exception:
            _LOGGER.warning("Cloud request failed.")
            response = None

        if response is not None:
            if not isinstance(getattr(response, 'status', None), int):
                return None
            if response.status in (HTTPStatus.OK, HTTPStatus.EXPECTATION_FAILED):
                try:
                    reply = await response.json()
                except Exception:
                    reply = None
                if response.status == HTTPStatus.OK:
                    return reply
                if endpoint == LOGIN_ENDPOINT:
                    return reply if _denied(reply) else None
                rejected = headers.get('CPToken')
                if rejected and (not isinstance(reply, dict)
                                 or reply.get('StateMsg') in TOKEN_REJECTED_MESSAGES):
                    if retry_on_token_rejected and await self._renew_rejected_token(rejected):
                        return await self.fetch(
                            method, endpoint, dict(headers, CPToken=self.CPToken), data,
                            retries=0, retry_on_token_rejected=False)
                    return None
                return reply if endpoint != DISCOVER_ENDPOINT else None

            release = getattr(response, 'release', None)
            if release is not None:
                release()
            if response.status == HTTPStatus.TOO_MANY_REQUESTS:
                self.rate_limited_until = (datetime.datetime.now()
                                           + datetime.timedelta(seconds=RATE_LIMIT_COOLDOWN))
                _LOGGER.warning("Cloud request rate limited.")
                return None
            if 300 <= response.status < 400:
                _LOGGER.warning("Cloud redirect refused.")
                return None
            _LOGGER.warning("Cloud request returned an unexpected status.")

        if retries <= 0:
            return None
        return await self.fetch(method, endpoint, headers, data, retries=retries - 1,
                                retry_on_token_rejected=retry_on_token_rejected)
