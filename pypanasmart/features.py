"""Extra appliance features beyond the climate / humidifier controls.

TaiSEIA 101 gives every feature a fixed service number per device type
(sleep, nanoeX, ECONAVI, filter alert, ...). A module's REGISTER answer says
which services the appliance has and whether each can be written; the
cloud's CommandList says the same for the writable ones. This table says
what each service means and how to show it, so any front end (Home
Assistant or another) can build entities from get_features() without
knowing service numbers.

Service meanings follow the TaiSEIA 101 tables as used by tsunglung/taixia
and n71154plus/panasonic_taiseia_local (see docs/NOTICE.md).
"""
from dataclasses import dataclass, field

from .local import enum_values

SWITCH = 'switch'
SELECT = 'select'
NUMBER = 'number'
SENSOR = 'sensor'
BINARY = 'binary_sensor'
BUTTON = 'button'

CONFIG = 'config'
DIAGNOSTIC = 'diagnostic'


@dataclass(frozen=True)
class Feature:
    """One appliance feature. key is stable and doubles as the HA
    translation key; name is the Smart App's Chinese label."""
    code: int
    key: str
    name: str
    platform: str
    # SWITCH: (off, on) raw values. Panasonic's beeper uses 0 = on.
    on_off: tuple = (0, 1)
    # SELECT: raw value -> label (None: one option per allowed value).
    options: dict = None
    # NUMBER / SENSOR
    unit: str = None
    scale: float = 1
    minimum: int = None
    maximum: int = None
    device_class: str = None
    category: str = None
    # BUTTON: value written when pressed.
    press_value: int = 0
    # Values that mean "no reading".
    invalid: tuple = (0xFFFF, 0xFF)
    # True: only offered when the appliance says the service is writable.
    needs_write: bool = False
    icon: str = None
    extra: dict = field(default_factory=dict)


AC_FEATURES = (
    Feature(0x05, 'sleep', '舒眠', SWITCH, needs_write=True, icon='mdi:sleep'),
    Feature(0x08, 'nanoe', 'nanoeX', SWITCH, needs_write=True, icon='mdi:atom'),
    Feature(0x0B, 'on_timer', '時間到開', NUMBER, unit='min', minimum=0,
            maximum=1440, needs_write=True, category=CONFIG,
            icon='mdi:timer-play-outline'),
    Feature(0x0C, 'off_timer', '時間到關', NUMBER, unit='min', minimum=0,
            maximum=1440, needs_write=True, category=CONFIG,
            icon='mdi:timer-off-outline'),
    Feature(0x11, 'horizontal_vane', '左右風向設定', SELECT, needs_write=True,
            icon='mdi:arrow-left-right'),
    Feature(0x12, 'filter_alert', '濾網清洗通知', BINARY,
            device_class='problem', category=DIAGNOSTIC, icon='mdi:air-filter'),
    Feature(0x12, 'filter_reset', '濾網已清洗', BUTTON, press_value=0,
            needs_write=True, category=CONFIG, icon='mdi:air-filter'),
    Feature(0x14, 'indoor_humidity', '室內濕度', SENSOR, unit='%',
            device_class='humidity'),
    Feature(0x16, 'air_quality_detect', '空氣偵測', SWITCH, needs_write=True,
            icon='mdi:air-filter'),
    Feature(0x17, 'mildew_proof', '乾燥防霉', SWITCH, needs_write=True,
            icon='mdi:water-off'),
    Feature(0x18, 'self_clean', '自體淨', SWITCH, needs_write=True,
            icon='mdi:broom'),
    Feature(0x1A, 'boost', '急速', SWITCH, needs_write=True,
            icon='mdi:clock-fast'),
    Feature(0x1B, 'econavi', 'ECONAVI', SWITCH, needs_write=True,
            icon='mdi:leaf'),
    Feature(0x1D, 'child_lock', '操作鎖定', SWITCH, needs_write=True,
            category=CONFIG, icon='mdi:lock'),
    Feature(0x1E, 'beeper', '操作提示音', SWITCH, on_off=(1, 0),
            needs_write=True, category=CONFIG, icon='mdi:volume-high'),
    Feature(0x1F, 'display', '顯示', SELECT, needs_write=True,
            category=CONFIG, icon='mdi:brightness-6'),
    Feature(0x24, 'current', '室外機電流', SENSOR, unit='A',
            device_class='current', category=DIAGNOSTIC),
    Feature(0x27, 'power', '即時功率', SENSOR, unit='W',
            device_class='power'),
    Feature(0x29, 'error_code', '錯誤碼', SENSOR, category=DIAGNOSTIC,
            invalid=(0xFFFF,), icon='mdi:alert-circle-outline'),
    # Models with a PM2.5 sensor (not the UJ). The module sends a new
    # sample about every 5 minutes; 0x38 keeps it sampling while off.
    Feature(0x37, 'pm25', 'PM2.5', SENSOR, unit='µg/m³', device_class='pm25'),
    Feature(0x38, 'pm25_when_off', 'PM2.5 關機偵測', SWITCH, needs_write=True,
            category=CONFIG, icon='mdi:air-filter'),
)

DEHUMIDIFIER_FEATURES = (
    Feature(0x02, 'off_timer', '時間到關', NUMBER, unit='h', minimum=0,
            maximum=12, needs_write=True, category=CONFIG,
            icon='mdi:timer-off-outline'),
    Feature(0x0B, 'filter_alert', '濾網清洗通知', BINARY,
            device_class='problem', category=DIAGNOSTIC, icon='mdi:air-filter'),
    Feature(0x0C, 'light', '照明', SWITCH, needs_write=True,
            icon='mdi:lightbulb'),
    Feature(0x0D, 'nanoe', 'nanoeX', SWITCH, needs_write=True, icon='mdi:atom'),
    Feature(0x0F, 'side_vent', '側吹', SWITCH, needs_write=True),
    Feature(0x10, 'quiet', '靜音', SWITCH, needs_write=True,
            icon='mdi:volume-off'),
    Feature(0x12, 'error_code', '錯誤碼', SENSOR, category=DIAGNOSTIC,
            invalid=(0xFFFF,), icon='mdi:alert-circle-outline'),
    Feature(0x13, 'mildew_proof', '乾燥防霉', SWITCH, needs_write=True,
            icon='mdi:water-off'),
    Feature(0x16, 'child_lock', '操作鎖定', SWITCH, needs_write=True,
            category=CONFIG, icon='mdi:lock'),
    Feature(0x18, 'beeper', '操作提示音', SWITCH, on_off=(1, 0),
            needs_write=True, category=CONFIG, icon='mdi:volume-high'),
    Feature(0x19, 'current', '電流', SENSOR, unit='A', scale=0.1,
            device_class='current', category=DIAGNOSTIC),
    Feature(0x1A, 'voltage', '電壓', SENSOR, unit='V',
            device_class='voltage', category=DIAGNOSTIC),
    Feature(0x1B, 'power_factor', '功率因數', SENSOR, unit='%',
            device_class='power_factor', category=DIAGNOSTIC),
    Feature(0x1C, 'power', '即時功率', SENSOR, unit='W',
            device_class='power'),
    Feature(0x25, 'pm25', 'PM2.5', SENSOR, unit='µg/m³', device_class='pm25'),
    Feature(0x52, 'filter_reset', '濾網重置', BUTTON, press_value=1,
            needs_write=True, category=CONFIG, icon='mdi:air-filter'),
    Feature(0x55, 'on_timer', '時間到開', NUMBER, unit='h', minimum=0,
            maximum=12, needs_write=True, category=CONFIG,
            icon='mdi:timer-play-outline'),
)

# Device types below are built from the bundled catalog and TaiSEIA tables;
# they could not be tried on real appliances. Writes are offered only where
# the catalog or REGISTER says the service is writable, and nothing starts
# a wash or a dry cycle remotely.
MIN = 'min'
HOURS = 'h'

PURIFIER_FEATURES = (
    Feature(0x00, 'power', '電源', SWITCH, needs_write=True, icon='mdi:power'),
    Feature(0x01, 'fan_speed', '風量', SELECT, needs_write=True, icon='mdi:fan',
            options={0: 'auto', 2: 'low', 3: 'medium', 4: 'high'}),
    Feature(0x07, 'nanoe', 'nanoeX', SWITCH, needs_write=True, icon='mdi:atom'),
    Feature(0x50, 'pm25', 'PM2.5', SENSOR, unit='µg/m³', device_class='pm25'),
    Feature(0x51, 'pm25_level', 'PM2.5 等級', SENSOR, icon='mdi:blur'),
    Feature(0x52, 'odor_level', '異味等級', SENSOR, icon='mdi:scent'),
    Feature(0x53, 'off_timer', '時間到關', NUMBER, unit=MIN, minimum=0,
            maximum=1440, needs_write=True, category=CONFIG,
            icon='mdi:timer-off-outline'),
)

ERV_FEATURES = (
    Feature(0x00, 'power', '運轉狀態', SWITCH, needs_write=True, icon='mdi:power'),
    Feature(0x0F, 'error_code', '異常狀態', SENSOR, category=DIAGNOSTIC,
            invalid=(0xFFFF,), icon='mdi:alert-circle-outline',
            extra={'list_labels': True}),
    Feature(0x15, 'ventilation_mode', '換氣模式', SELECT, needs_write=True,
            options={1: 'heat_exchange', 2: 'normal'}, icon='mdi:hvac'),
    Feature(0x50, 'on_timer', '時間到開', NUMBER, unit=HOURS, minimum=0,
            maximum=23, needs_write=True, category=CONFIG,
            icon='mdi:timer-play-outline'),
    Feature(0x51, 'off_timer', '時間到關', NUMBER, unit=HOURS, minimum=0,
            maximum=23, needs_write=True, category=CONFIG,
            icon='mdi:timer-off-outline'),
    Feature(0x52, 'filter_clean_reset', '清潔時間重置', BUTTON, press_value=0,
            needs_write=True, category=CONFIG, icon='mdi:air-filter'),
    Feature(0x52, 'filter_replace_reset', '更換時間重置', BUTTON, press_value=1,
            needs_write=True, category=CONFIG, icon='mdi:air-filter'),
    Feature(0x53, 'filter_clean_remaining', 'OA過濾器清掃剩餘時間', SENSOR,
            unit=HOURS, device_class='duration', icon='mdi:air-filter'),
    Feature(0x54, 'filter_replace_remaining', 'OA過濾器更換剩餘時間', SENSOR,
            unit=HOURS, device_class='duration', icon='mdi:air-filter'),
    Feature(0x55, 'filter_replace_cycle', 'OA過濾器更換週期', SELECT,
            needs_write=True, category=CONFIG, icon='mdi:calendar-sync',
            options={0: 'cycle_120', 1: 'cycle_150', 2: 'cycle_180'}),
    Feature(0x56, 'fan_speed', '風量', SELECT, needs_write=True, icon='mdi:fan',
            options={0: 'low', 1: 'high'}),
)

DRYER_FEATURES = (
    Feature(0x00, 'power', '電源', SWITCH, needs_write=True, icon='mdi:power'),
    Feature(0x01, 'run_state', '運轉狀態', SENSOR, device_class='enum',
            options={0: 'stopped', 1: 'paused', 2: 'running'}),
    Feature(0x02, 'heater', '加熱狀態', SENSOR, device_class='enum',
            options={0: 'low', 1: 'high'}, icon='mdi:heat-wave'),
    Feature(0x03, 'dry_mode', '運轉模式', SELECT, needs_write=True,
            options={0: 'standard', 1: 'thick', 2: 'long', 3: 'short',
                     4: 'reserved'}, icon='mdi:tumble-dryer'),
    Feature(0x04, 'run_time', '運轉時間', NUMBER, unit=HOURS, minimum=0,
            maximum=12, needs_write=True, icon='mdi:timer-outline'),
    Feature(0x05, 'remaining_time', '剩餘時間', SENSOR, unit=MIN,
            device_class='duration'),
    Feature(0x06, 'dry_state', '乾燥狀態', SENSOR, device_class='enum',
            options={0: 'fan', 1: 'drying'}),
    Feature(0x08, 'fan_speed', '風量', SELECT, needs_write=True, icon='mdi:fan',
            options={0: 'low', 1: 'medium', 2: 'high'}),
    Feature(0x09, 'temperature', '溫度', SENSOR, unit='°C',
            device_class='temperature'),
    Feature(0x0A, 'error_code', '異常代碼', SENSOR, category=DIAGNOSTIC,
            invalid=(0xFFFF,), icon='mdi:alert-circle-outline'),
    Feature(0x0F, 'energy_total', '累計耗電', SENSOR, unit='kWh',
            device_class='energy', extra={'state_class': 'total_increasing'}),
    Feature(0x15, 'reservation_remaining', '預約殘時間', SENSOR, unit=MIN,
            device_class='duration'),
)

WASHER_FEATURES = (
    Feature(0x50, 'run_state', '運轉情報', SENSOR, device_class='enum',
            options={1: 'standby', 2: 'running', 3: 'scheduled',
                     4: 'scheduled', 5: 'finished'},
            icon='mdi:washing-machine'),
    Feature(0x54, 'stage', '工程訊息', SENSOR, icon='mdi:progress-clock',
            extra={'list_labels': True}),
    Feature(0x55, 'course', '行程別訊息', SENSOR, icon='mdi:format-list-bulleted',
            extra={'list_labels': True}),
    Feature(0x13, 'remaining_time', '洗衣殘時間', SENSOR, unit=MIN,
            device_class='duration'),
    Feature(0x41, 'remaining_time', '洗衣殘時間', SENSOR, unit=MIN,
            device_class='duration'),
    Feature(0x15, 'reservation_remaining', '預約殘時間', SENSOR, unit=MIN,
            device_class='duration'),
    Feature(0x19, 'error_code', '異常代碼', SENSOR, category=DIAGNOSTIC,
            invalid=(0xFFFF,), icon='mdi:alert-circle-outline'),
)

_FRIDGE_LEVEL = {0: 'low', 2: 'medium', 4: 'high'}
_FRIDGE_MODE = {0: 'inactive', 1: 'active', 2: 'available'}

FRIDGE_FEATURES = (
    Feature(0x00, 'freezer_setting', '冷凍庫溫設定', SELECT, needs_write=True,
            options=_FRIDGE_LEVEL, icon='mdi:snowflake'),
    Feature(0x01, 'fridge_setting', '冷藏庫溫設定', SELECT, needs_write=True,
            options=_FRIDGE_LEVEL, icon='mdi:fridge-outline'),
    Feature(0x57, 'partial_freeze_setting', '微凍結室溫設定', SELECT,
            needs_write=True, options={**_FRIDGE_LEVEL, 6: 'ice_temperature'},
            icon='mdi:snowflake-thermometer'),
    Feature(0x0C, 'eco', 'ECO設定', SWITCH, needs_write=True, icon='mdi:leaf'),
    Feature(0x50, 'defrosting', '除霜設定', BINARY, icon='mdi:snowflake-melt'),
    Feature(0x52, 'ice_making_stop', '製冰停止', SWITCH, needs_write=True,
            icon='mdi:cube-off-outline'),
    Feature(0x53, 'quick_ice', '快速製冰', SWITCH, needs_write=True,
            icon='mdi:cube-outline'),
    Feature(0x56, 'fresh_freeze', '新鮮急凍結', SELECT, needs_write=True,
            options={0: 'normal', 1: 'cool', 2: 'quick_cool', 3: 'quick_freeze'},
            icon='mdi:snowflake-alert'),
    Feature(0x5A, 'winter_mode', '冬季模式', SENSOR, device_class='enum',
            options=_FRIDGE_MODE),
    Feature(0x5B, 'shopping_mode', '購物模式', SENSOR, device_class='enum',
            options=_FRIDGE_MODE),
    Feature(0x5C, 'away_mode', '外出模式', SENSOR, device_class='enum',
            options=_FRIDGE_MODE),
)

FEATURES = {1: AC_FEATURES, 2: FRIDGE_FEATURES, 3: WASHER_FEATURES,
            4: DEHUMIDIFIER_FEATURES, 6: DRYER_FEATURES, 8: PURIFIER_FEATURES,
            14: ERV_FEATURES}

# The cloud's lists for these types name only writable services, so a
# read-only feature needs REGISTER. The catalog lists of the other types
# also name read-only services (PM2.5, remaining time, ...).
WRITABLE_ONLY_LISTS = {1, 4}

# Option keys are language-neutral; Home Assistant translates them
# (Panasonic app wording: 亮 / 暗 / 關 / 自動).
DISPLAY_LABELS = {0: 'bright', 1: 'dim', 2: 'off', 3: 'auto'}
VANE_LABELS = {0: 'auto'}


def _cloud_codes(command_list):
    """Writable service codes in a cloud-shaped CommandList."""
    codes = set()
    for command in (command_list or {}).get('list', []):
        try:
            codes.add(int(str(command['CommandType']), 16))
        except (KeyError, ValueError):
            continue
    return codes


def available_features(device_type, services=None, command_list=None):
    """The features this appliance has.

    services: REGISTER services {code: {'writable', 'hi', 'lo', 'value'}}
    (None when the module was never asked). command_list: the cloud's
    CommandList. With REGISTER, a feature needs its service listed (and
    writable when it needs writing). Without it, only writable features the
    CommandList names are offered, since the cloud says nothing about
    read-only services."""
    table = FEATURES.get(int(device_type or 0), ())
    cloud = _cloud_codes(command_list)
    result = []
    for feature in table:
        if services is not None:
            service = services.get(feature.code)
            if service is None:
                continue
            if feature.needs_write and not service.get('writable'):
                continue
        elif feature.code not in cloud:
            continue
        elif not feature.needs_write and int(device_type or 0) in WRITABLE_ONLY_LISTS:
            continue
        result.append(feature)
    return result


def select_options(feature, service=None, command_list=None):
    """[(raw, label)] for a SELECT feature."""
    labels = feature.options or (
        DISPLAY_LABELS if feature.key == 'display' else
        VANE_LABELS if feature.key == 'horizontal_vane' else {})
    values = None
    if service is not None:
        values = enum_values(service)
    else:
        for command in (command_list or {}).get('list', []):
            try:
                code = int(str(command['CommandType']), 16)
            except (KeyError, ValueError):
                continue
            if code == feature.code and command.get('ParameterType') == 'enum':
                values = [int(p[1]) for p in command.get('Parameters', [])]
    if not values:
        values = sorted(labels) or [0, 1]
    default = 'position_{}' if feature.key == 'horizontal_vane' else '{}'
    return [(v, labels.get(v, default.format(v))) for v in values]


def number_range(feature, service=None):
    """(min, max) for a NUMBER feature, narrowed by REGISTER when known.
    Timers report their maximum as one 16-bit value."""
    low = feature.minimum if feature.minimum is not None else 0
    high = feature.maximum if feature.maximum is not None else 0xFFFF
    if service is not None and service.get('value'):
        high = min(high, service['value']) if high else service['value']
    return low, high


def enum_states(feature):
    """Distinct option keys of an enum SENSOR, in order."""
    return list(dict.fromkeys((feature.options or {}).values()))


def list_label(feature, raw, command_list):
    """The label the command list gives this raw value (model-specific
    lists such as a washer's courses), or None."""
    for command in (command_list or {}).get('list', []):
        try:
            code = int(str(command['CommandType']), 16)
        except (KeyError, ValueError):
            continue
        if code != feature.code:
            continue
        for param in command.get('Parameters') or []:
            try:
                if int(param[1]) == int(raw):
                    return str(param[0]).strip() or None
            except (TypeError, ValueError, IndexError):
                continue
    return None


def decode(feature, raw):
    """Raw service value -> value to show (None for no reading)."""
    if raw is None:
        return None
    try:
        raw = int(raw)
    except (TypeError, ValueError):
        return None
    if raw in feature.invalid and feature.platform in (SENSOR, NUMBER):
        return None
    if feature.platform == SWITCH:
        return raw == feature.on_off[1]
    if feature.platform == SENSOR and feature.options:
        return feature.options.get(raw)
    if feature.platform == BINARY:
        return raw != 0
    if feature.platform in (SENSOR, NUMBER):
        value = raw * feature.scale
        return int(value) if feature.scale == 1 else round(value, 3)
    return raw


def encode(feature, value):
    """Value from a front end -> raw service value to write."""
    if feature.platform == SWITCH:
        return feature.on_off[1] if value else feature.on_off[0]
    if feature.platform == BUTTON:
        return feature.press_value
    if feature.platform == NUMBER:
        return int(round(float(value) / feature.scale))
    return int(value)
