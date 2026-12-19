"""Build a cloud-shaped command list from a module's REGISTER answer.

The REGISTER answer (TaiSEIA 101) lists every service with its R/W flag and
two bytes. Whether those bytes are a set of allowed values (bit mask) or a
min/max range is not in the answer, so SERVICE_KINDS says it per service
(per protocol, not per model). Labels are TaiSEIA's meaning, with
Panasonic's names where Panasonic uses the service for its own feature.
"""
import json
from functools import lru_cache
from importlib import resources

from .local import enum_values

ENUM, RANGE, RANGE_AUTO, TIMER = 'enum', 'range', 'rangeA', 'timer'
# A bit mask on some modules, a min/max index range on others (F-Y24EX
# answers hi 0, lo 6 for 40%..70%; F-YV34NNK answers mask 0x007F).
INDEX_SET = 'index_set'

ON_OFF = {0: '關閉', 1: '開啟'}
POWER = {0: '停止', 1: '運轉'}

# device type -> service -> (name, kind, labels or unit)
SERVICE_KINDS = {
    1: {  # air conditioner
        0x00: ('電源', ENUM, POWER),
        0x01: ('運轉', ENUM, {0: '冷氣', 1: '除濕', 2: '送風', 3: '自動', 4: '暖氣'}),
        0x02: ('風量設定', RANGE_AUTO, None),
        0x03: ('溫度設定', RANGE, '度'),
        0x05: ('舒眠', ENUM, ON_OFF),
        0x08: ('nanoeX', ENUM, ON_OFF),
        0x0B: ('時間到開', TIMER, '分'),
        0x0C: ('時間到關', TIMER, '分'),
        0x0F: ('上下風向設定', RANGE_AUTO, None),
        0x11: ('左右風向設定', RANGE_AUTO, None),
        0x17: ('防霉', ENUM, ON_OFF),
        0x1A: ('急速', ENUM, ON_OFF),
        0x1B: ('ECONAVI', ENUM, ON_OFF),
        0x1E: ('操作提示音', ENUM, {0: '開啟', 1: '關閉'}),  # Panasonic: 0 = on
        0x1F: ('顯示', ENUM, None),
    },
    4: {  # dehumidifier
        0x00: ('電源', ENUM, POWER),
        0x01: ('功能選擇', ENUM, {
            0: '連續除濕', 1: '乾燥防霉（待機）', 2: '自動除濕', 3: '送風模式',
            4: '衣物乾燥', 5: '空氣清淨', 6: '濕度設定', 7: '防蹣',
            8: '除臭', 9: '智慧節能', 10: '快速除濕', 11: '靜音除濕'}),
        0x02: ('時間到關', TIMER, '小時'),
        0x04: ('濕度設定', INDEX_SET, {n: f'{40 + 5 * n}%' for n in range(13)}),
        0x09: ('風向', ENUM, {0: '固定', 1: '向下', 2: '向上', 3: '自動'}),
        0x0D: ('nanoeX', ENUM, ON_OFF),
        0x0E: ('風量', ENUM, {0: '自動', 1: '弱', 2: '中', 3: '強'}),
        0x18: ('操作提示音', ENUM, {0: '開啟', 1: '關閉'}),  # Panasonic: 0 = on
    },
}

DEVICE_NAMES = {1: '冷氣機', 2: '冰箱', 3: '洗衣機', 4: '除濕機', 6: '乾衣機',
                8: '空氣清淨機', 14: '全熱交換器'}


@lru_cache(maxsize=1)
def _bundled():
    """ModelType -> command list, from the bundled catalog (data/
    command_list.json, from n71154plus/panasonic_taiseia_local, MIT; see
    docs/NOTICE.md). Same shape as the cloud's CommandList entries."""
    try:
        text = resources.files(__package__).joinpath(
            'data/command_list.json').read_text(encoding='utf-8')
        models = json.loads(text).get('CommandList', [])
    except (OSError, ValueError):
        return {}
    catalog = {}
    for model in models:
        for entry in (model.get('JSON') or [])[:1]:
            # The outer ModelType is what the cloud matches on; the inner
            # one can differ (F657 holds F656's list) and is kept as an alias.
            for key in (model.get('ModelType'), entry.get('ModelType')):
                if key and key not in catalog:
                    catalog[key] = dict(entry, Source='catalog')
    return catalog


def bundled_command_list(model_type, device_type=None):
    """The bundled command list for a ModelType (and device type, when
    given), or None."""
    entry = _bundled().get(model_type or '')
    if entry is None:
        return None
    if device_type is not None and int(entry.get('DeviceType') or 0) != int(device_type):
        return None
    return entry


def bundled_model_types(device_type=None):
    """Every ModelType in the bundled catalog, optionally for one type."""
    return sorted(k for k, v in _bundled().items()
                  if device_type is None or int(v.get('DeviceType') or 0) == int(device_type))


def _command(code, name, kind, extra, service):
    entry = {'CommandType': f'0x{code:02X}', 'CommandName': name,
             'ParameterUnit': ''}
    if kind == INDEX_SET:
        labels = extra or {}
        entry['ParameterType'] = 'enum'
        entry['Parameters'] = [[labels.get(v, f'{name} {v}'), v]
                               for v in index_set_values(service)]
    elif kind == ENUM:
        labels = extra or {}
        entry['ParameterType'] = 'enum'
        entry['Parameters'] = [[labels.get(v, f'{name} {v}'), v]
                               for v in enum_values(service)]
    elif kind == RANGE:
        entry['ParameterType'] = 'range'
        entry['ParameterUnit'] = extra or ''
        entry['Parameters'] = [['Min', service['hi']], ['Max', service['lo']]]
    elif kind == TIMER:
        entry['ParameterType'] = 'range'
        entry['ParameterUnit'] = extra or ''
        entry['Parameters'] = [['Min', 0], ['Max', service['value']]]
    elif kind == RANGE_AUTO:
        values = enum_values(service)
        steps = [v for v in values if v > 0]
        entry['ParameterType'] = 'rangeA'
        entry['Parameters'] = (([['Auto', 0]] if 0 in values else []) +
                               ([['Min', min(steps)], ['Max', max(steps)]]
                                if steps else []))
    return entry


def index_set_values(service):
    """Allowed indexes of a service that is either a bit mask or a
    min/max range. A mask whose bits start at 0 with no gaps is taken as a
    mask; otherwise, when the two bytes make a small ascending range, as
    that range."""
    values = enum_values(service)
    contiguous = values and values == list(range(values[-1] + 1))
    low, high = service.get('hi', 0), service.get('lo', 0)
    if not contiguous and low <= high <= 15:
        return list(range(low, high + 1))
    return values


def command_list_from_register(register):
    """Cloud-shaped CommandList ({'DeviceType', 'ModelType', 'list'}) for
    the writable services this library knows how to use."""
    device_type = register.get('device_type')
    kinds = SERVICE_KINDS.get(device_type, {})
    commands = []
    for code, service in sorted(register.get('services', {}).items()):
        if not service.get('writable') or code not in kinds:
            continue
        name, kind, extra = kinds[code]
        commands.append(_command(code, name, kind, extra, service))
    return {
        'DeviceType': device_type,
        'DeviceName': DEVICE_NAMES.get(device_type, ''),
        'ModelType': model_type(register.get('model', '')),
        'ProtocalType': 'SAANET',
        'ProtocalVersion': register.get('saanet_version', ''),
        'Source': 'register',
        'list': commands,
    }


def model_type(model):
    """'UJ-24460A10' -> 'UJ'; 'FYTW-26150A03' -> 'FYTW'."""
    return (model or '').split('-', 1)[0]


def default_name(register, mac):
    """'UJ 0002': model type plus the end of the MAC, stable and unique."""
    return f"{model_type(register.get('model')) or 'Panasonic'} {mac[-4:]}".strip()


def device_from_scan(found, name=None):
    """A device dict like the cloud's, for a module found on the LAN with a
    REGISTER answer. Returns None if the module gave no REGISTER answer."""
    register = found.get('register')
    if not register:
        return None
    mac = (found.get('mac') or '').upper()
    return {
        'DeviceID': 1,
        'DeviceType': register['device_type'],
        'NickName': name or default_name(register, mac),
        'AreaID': None,
        'ModelType': model_type(register.get('model')),
        'Model': register.get('model', ''),
        'GWID': mac,
        'auth': '',
        'CommandList': command_list_from_register(register),
        'LocalHost': found.get('host'),
        'LocalOnly': True,
    }
