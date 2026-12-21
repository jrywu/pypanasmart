# pypanasmart API reference

[Usage](README.en.md) · [繁體中文](API.md)

Version 2.2.1. The public classes are `PanaSmart` and `Appliance` (an alias for `PanasonicAppliance`). The prefix `async` marks coroutine methods.

## Contents

- [Update frequency and cloud rate limits](#rate-limits)
- [PanaSmart · Connection and discovery](#connection)
- [PanaSmart · Appliance list](#appliance-list)
- [Appliance · Identity and status](#status)
- [Appliance · Controls](#controls)
- [Appliance · Model features](#features)
- [Appliance · Energy](#energy)

<a name="rate-limits"></a>

## Update frequency and cloud rate limits

Each `PanaSmart` instance tracks its own limits.

- A local module can reuse a bulk read for two seconds.
- Without a local module, `async_update()` can return True within 300 seconds of the last attempt without reading new data.
- The first cloud status request starts a 300-second window for that appliance. The first 30 seconds allow multiple requests. For the remaining 270 seconds, status reads use cached values. Missing fields can cause a read to fail.
- `force=True` skips the appliance update interval. The cloud window still applies, even after local failure. Control commands can still run during this window.
- Each client spaces cloud request starts at least one second apart. HTTP 429 stops cloud requests for 60 seconds.
- `async_update_energy()` waits at least 300 seconds between cloud attempts per appliance. Failed attempts count. This limit applies even with `force_cloud=True`. Direct calls to `get_power_log()` skip this energy check.

<a name="connection"></a>

## PanaSmart · Connection and discovery

| Methods without parameters | Behavior |
| --- | --- |
| `PanaSmart.get_local_hosts()` | Return a mapping of appliance names to configured local IP addresses. |

### `PanaSmart(debug=False, token_path=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `debug` | `bool` | `False` | Enable diagnostic logging. Disabled by default. |
| `token_path` | `str / os.PathLike / None` | `None` | Path to the private login token file. None selects cptoken.json in the system temporary directory. The parent directory must exist and allow writes. Each account needs a separate file. |

**Returns** `PanaSmart` — Creates a client without signing in or discovering appliances.

### `async PanaSmart.async_init_local_only(networks=None, names=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `networks` | `Iterable[str] / None` | `None` | IPv4 networks in CIDR notation. None reads directly connected networks from /proc/net/route on Linux. An unavailable file yields no automatic targets. An empty list scans nothing. |
| `names` | `dict[str, str] / None` | `None` | Map module MAC addresses to appliance names. Keys contain 12 hexadecimal digits without separators. Case does not matter. None keeps generated names. |

**Returns** `list[Appliance]` — Replaces the current list with discovered appliances and disables cloud control. Returns an empty list if none qualify.

### `async PanaSmart.async_scan_local(networks=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `networks` | `Iterable[str] / None` | `None` | IPv4 networks in CIDR notation. None reads directly connected networks from /proc/net/route on Linux. An unavailable file yields no automatic targets. An empty list scans nothing. |

**Returns** `list[dict]` — Returns records with host, mac, xml and register in IP order. Refreshes discovery caches without creating appliance objects.

### `async PanaSmart.async_login(username, password, session=None, host=PANASMARTHOST)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `username` | `str` | Required | Smart App account identifier for authentication when no usable token exists. |
| `password` | `str` | Required | Smart App password for this account. The client uses it to request a new token. |
| `session` | `aiohttp.ClientSession / None` | `None` | HTTP session for cloud requests. The caller closes a supplied session. With None, the library creates a session when necessary. |
| `host` | `str` | `PANASMARTHOST` | Smart App server hostname. PANASMARTHOST resolves to ems2.panasonic.com.tw. |

**Returns** `list[Appliance]` — Signs in and sets the appliance list. Rejected credentials raise AuthError. An unavailable list raises CannotConnect. Both inherit from PanasonicError.

### `async PanaSmart.init(username, password, session=None, host=PANASMARTHOST)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `username` | `str` | Required | Smart App account identifier for authentication when no usable token exists. |
| `password` | `str` | Required | Smart App password for this account. The client uses it to request a new token. |
| `session` | `aiohttp.ClientSession / None` | `None` | HTTP session for cloud requests. The caller closes a supplied session. With None, the library creates a session when necessary. |
| `host` | `str` | `PANASMARTHOST` | Smart App server hostname. PANASMARTHOST resolves to ems2.panasonic.com.tw. |

**Returns** `list[Appliance] / None` — Signs in and sets the appliance list. Returns None if the list is unavailable.

### `async PanaSmart.async_setup_local(hosts=None, arp=None, scan=False, networks=None, cloud_only=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `hosts` | `dict[str, str] / str / None` | `None` | Map appliance names or GWIDs to IP addresses. Text uses key = IP assignments separated by commas or newlines. Priority is GWID, name, ARP, then scan results. None supplies no overrides. |
| `arp` | `dict[str, str] / None` | `None` | Map MAC addresses to IP addresses. Keys contain 12 lowercase hexadecimal digits without separators. None reads /proc/net/arp. An empty dictionary skips the system table. |
| `scan` | `bool` | `False` | True permits a network scan if manual mappings and ARP leave modules unresolved. False skips active discovery. |
| `networks` | `Iterable[str] / None` | `None` | IPv4 networks in CIDR notation. Used only when scan is True and discovery is necessary. None reads connected networks from /proc/net/route. An empty list scans nothing. |
| `cloud_only` | `Iterable[str] / None` | `None` | GWIDs to exclude from local resolution, regardless of case. None excludes no appliances. Existing module bindings remain in place. |

**Returns** `dict[str, str]` — Configures local control for account appliances. Returns a mapping of appliance names to local IP addresses.

### `PanaSmart.set_local_host(gwid, host)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `gwid` | `str` | Required | Gateway ID of the target appliance. It must match get_gwid() exactly. |
| `host` | `str / None` | Required | Local module IP address. None removes the mapping. Assignment does not verify module identity. |

**Returns** `None` — Adds, replaces or removes the module address mapping.

### `PanaSmart.set_cloud_control(enabled)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `enabled` | `bool` | Required | False disables cloud status reads and commands. True permits them for account appliances. Appliances created by local-only discovery remain local. |

**Returns** `None` — Changes the cloud control setting. Energy logs use separate requests.

### `async PanaSmart.async_check_module(ip, mac)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `ip` | `str` | Required | Local IP address of the module that supplies /device.xml. |
| `mac` | `str / None` | Required | Expected MAC address as 12 lowercase hexadecimal digits. None checks only whether the module responds. |

**Returns** `bool` — True if the module responds and satisfies the identity check.

### `async PanaSmart.async_resolve_local(arp=None, initial=False)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `arp` | `dict[str, str] / None` | `None` | Map MAC addresses to IP addresses. Keys contain 12 lowercase hexadecimal digits without separators. None reads /proc/net/arp. An empty dictionary skips the system table. |
| `initial` | `bool` | `False` | True logs missing module addresses. False suppresses that message. The flag does not force a network scan. |

**Returns** `None` — Resolves missing modules and modules with at least three consecutive failures. Updates address mappings.

### `async PanaSmart.async_maintain_local(arp=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `arp` | `dict[str, str] / None` | `None` | Map MAC addresses to IP addresses. Keys contain 12 lowercase hexadecimal digits without separators. None reads /proc/net/arp. An empty dictionary skips the system table. |

**Returns** `bool` — True if resolution ran. Returns False when local control is off or fewer than 600 seconds have elapsed since resolution.

### `async PanaSmart.async_add_unlisted(arp=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `arp` | `dict[str, str] / None` | `None` | Map MAC addresses to IP addresses. Keys contain 12 lowercase hexadecimal digits without separators. None reads /proc/net/arp. An empty dictionary skips the system table. |

**Returns** `list[Appliance]` — Builds missing cloud command lists from module responses. Returns newly added appliances.

<a name="appliance-list"></a>

## PanaSmart · Appliance list

`async_login()`, `init()` and `async_init_local_only()` build the appliance list. `async_add_unlisted()` adds modules that the cloud list does not include. The methods in this section read or filter the list.

| Methods without parameters | Behavior |
| --- | --- |
| `PanaSmart.get_all_appliances()` | Return the current appliance list or None before initialization. |

### `PanaSmart.get_appliance_by_name(name)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `name` | `str` | Required | Exact appliance display name. The comparison is case-sensitive. |

**Returns** `Appliance / None` — Returns the first match or None before initialization or when no match exists.

### `PanaSmart.get_appliance_by_id(id)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `id` | `str` | Required | Exact case-sensitive identifier from get_id(). This is currently the GWID. |

**Returns** `Appliance / None` — Returns the first match or None before initialization or when no match exists.

### `PanaSmart.select_appliances(gwids)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `gwids` | `Iterable[str] / None` | Required | GWIDs to retain, regardless of case. An empty list removes all entries. None preserves the current selection without restoring removed entries. |

**Returns** `list[Appliance] / None` — Replaces the current list while preserving order. Returns None before initialization.

<a name="status"></a>

## Appliance · Identity and status

| Methods without parameters | Behavior |
| --- | --- |
| `Appliance.get_name()`<br>`Appliance.get_model()`<br>`Appliance.get_device_type()`<br>`Appliance.get_area_id()` | Return the name, model, numeric appliance type or area ID, respectively. |
| `Appliance.get_id()`<br>`Appliance.get_gwid()` | Both methods currently return the gateway ID (GWID). |
| `Appliance.get_local_host()`<br>`Appliance.get_connection()` | Return the module IP address or None, and the connection label, respectively. Labels are local, cloud and cloud (local failing). |
| `Appliance.get_status()` | Return cached status as a dictionary. Only air conditioners and dehumidifiers populate it. For other types, read individual features. |
| `Appliance.get_power()`<br>`Appliance.is_on()` | Read the cached power state or check whether it equals 'on'. |
| `Appliance.get_operation_mode()`<br>`Appliance.get_preset_mode()`<br>`Appliance.get_fan_mode()`<br>`Appliance.get_swing_mode()` | Read the operating mode, preset, fan speed or swing setting. |
| `Appliance.get_inside_temperature()`<br>`Appliance.get_outside_temperature()`<br>`Appliance.get_target_temperature()`<br>`async Appliance.get_temperatures()` | Read the indoor, outdoor or target temperature in °C. The last method returns a cached dictionary with temperatures, fan speed and swing settings. |
| `Appliance.get_current_humidity()`<br>`Appliance.get_target_humidity()`<br>`Appliance.get_tank_full()` | Read current humidity, target humidity (%) or the full tank indicator. |
| `Appliance.get_inside_temperature_average()`<br>`Appliance.get_outside_temperature_average()`<br>`Appliance.get_current_humidity_average()` | Return the average of the last 10 readings, rounded to 0.1. Return None before the first reading. |
| `Appliance.get_samples_state(name)`<br>`Appliance.restore_samples(name, state, max_age=1800)` | The first method returns the recent readings of one value, to store before a restart. The second method puts stored readings back into the average. `name` is `inside_temperature`, `outside_temperature` or `humidity`. Readings older than `max_age` seconds are not used. |
| `async Appliance.async_update_operation_mode()`<br>`async Appliance.async_update_fan_swing_mode()`<br>`async Appliance.async_update_temperatures()`<br>`async Appliance.async_update_humidity()` | Refresh the operating mode, fan and swing settings, temperatures or humidity, respectively. |

### `async PanaSmart.async_update(force=False)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `force` | `bool` | `False` | True skips the 300-second appliance check for appliances without a local module. False keeps that check. Cloud request limits apply in both cases. |

**Returns** `list[bool]` — Updates appliances in order and returns one result per appliance. Returns an empty list when there are no appliances.

### `async Appliance.async_update(force=False)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `force` | `bool` | `False` | True skips the 300-second appliance check for appliances without a local module. False keeps that check. Cloud request limits apply in both cases. |

**Returns** `bool` — False indicates a failed main status read. True can include cached data and does not guarantee that every feature updated.

<a name="controls"></a>

## Appliance · Controls

| Methods without parameters | Behavior |
| --- | --- |
| `async Appliance.power_on()`<br>`async Appliance.power_off()` | Switch power on or off and return the resulting power state. |
| `Appliance.get_operation_mode_list()`<br>`Appliance.get_preset_mode_list()`<br>`Appliance.get_fan_mode_list()`<br>`Appliance.get_swing_mode_list()`<br>`Appliance.get_fan_max_level()` | Check the available modes and maximum fan level. The preset list is None for appliances other than dehumidifiers. |
| `async Appliance.set_cooling_operation_mode()`<br>`async Appliance.set_dehumid_operation_mode()`<br>`async Appliance.set_auto_operation_mode()`<br>`async Appliance.set_heating_operation_mode()` | Select cool, dry, auto or heat mode, respectively. |
| `Appliance.get_temp_min()`<br>`Appliance.get_temp_max()` | Return the lower and upper temperature limits in °C. |
| `Appliance.get_humidity_min()`<br>`Appliance.get_humidity_max()` | Return the lower and upper relative humidity limits in percent. |

### `async Appliance.set_power(command)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `command` | `str` | Required | Requested power state. Only lowercase 'on' and 'off' send a power command. |

**Returns** `str` — Power state after the operation.

### `async Appliance.set_operation_mode(command)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `command` | `str` | Required | Mode from get_operation_mode_list(). Air conditioners support a subset of off, cool, dry, fan, auto and heat. Dehumidifiers use off or dry. Other inputs can switch on power before validation. |

**Returns** `str` — Returns the resulting setting. The previous value can remain if the command fails.

### `async Appliance.set_preset_mode(command)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `command` | `str` | Required | Exact dehumidifier preset from get_preset_mode_list(). An unsupported name leaves the current preset unchanged. |

**Returns** `str` — Returns the resulting setting. The previous value can remain if the command fails.

### `async Appliance.set_fan_mode(mode)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `mode` | `str / int` | Required | Fan setting from get_fan_mode_list(). Air conditioners accept auto or supported numeric levels. Dehumidifiers use model-specific names. Unsupported values leave the setting unchanged. |

**Returns** `str` — Returns the resulting setting. The previous value can remain if the command fails.

### `async Appliance.set_swing_mode(mode)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `mode` | `str / int` | Required | Swing setting from get_swing_mode_list(). Air conditioners accept auto or supported numeric positions. Dehumidifiers use model-specific names. Unsupported values leave the setting unchanged. |

**Returns** `str` — Returns the resulting setting. The previous value can remain if the command fails.

### `async Appliance.set_target_temperature(temperature)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `temperature` | `int` | Required | Target temperature in °C. The method clamps values to the limits from get_temp_min() and get_temp_max(). |

**Returns** `int` — Target temperature read back in °C.

### `async Appliance.set_target_humidity(humidity)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `humidity` | `int / float` | Required | Target relative humidity in percent. The method applies the limits from get_humidity_min() and get_humidity_max(), truncates to an integer and rounds to the nearest five percentage points. |

**Returns** `int` — Target relative humidity read back in percent.

<a name="features"></a>

## Appliance · Model features

Each appliance type has a fixed feature table. `get_features()` filters the table with the module's REGISTER answer. A feature stays only if the module lists its service. A feature that writes also needs a writable service. Discovery gives the REGISTER answer to the appliance when it reads one. Otherwise the appliance reads it from the module at the first `async_update_features()`. Without a REGISTER answer, the command list decides, and only writable features are available.

| Methods without parameters | Behavior |
| --- | --- |
| `Appliance.get_features()` | Return the list of Feature objects for this model. |
| `async Appliance.async_update_features()` | Refresh feature values. If a configured module fails to respond, the library skips cloud fallback for these features. |
| `async Appliance.async_load_register()` | Read or reuse the module capabilities. Return True when service data is available. |

### `Appliance.get_feature(key)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `key` | `str` | Required | Case-sensitive feature identifier matching Feature.key on this appliance. |

**Returns** `Feature / None` — Returns the first matching feature or None.

### `Appliance.get_feature_value(feature)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `feature` | `Feature` | Required | Feature object from this appliance's get_features() or get_feature(). This method requires the object instead of its key. |

**Returns** `bool / int / float / str / None` — Decoded cached value. Missing data can return None.

### `Appliance.get_feature_raw(feature)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `feature` | `Feature` | Required | Feature object from this appliance's get_features() or get_feature(). This method requires the object instead of its key. |

**Returns** `int / None` — Raw cached service value or None if unavailable.

### `Appliance.get_feature_options(feature)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `feature` | `Feature` | Required | Select feature object. The module capabilities and model command list determine its available options. |

**Returns** `list[tuple[int, str]]` — Each pair contains the raw integer code and its display label.

### `Appliance.get_feature_range(feature)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `feature` | `Feature` | Required | Numeric feature object. The module can impose a lower maximum than the model default. |

**Returns** `tuple` — Returns the minimum and maximum in that order.

### `async Appliance.async_set_feature(feature, value=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `feature` | `Feature / str` | Required | Writable feature object or key. A string selects the first writable feature with that exact key on the appliance. |
| `value` | `bool / int / float / None` | `None` | Switches use booleans. Numbers use the feature scale and round to an integer. Selects use raw integer codes from get_feature_options(). Buttons ignore the value. Omit it only for buttons. None switches a switch off. |

**Returns** `bool` — True indicates acceptance and updates the cache. Missing or read-only features raise ValueError. Invalid conversions can raise TypeError or ValueError.

### `Appliance.set_register(register)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `register` | `dict / None` | Required | Module REGISTER response. Its services field maps service codes to capabilities. None or a missing services field leaves existing data unchanged. |

**Returns** `None` — Stores the module service definitions for feature queries.

### `Appliance.setup_command_list(device)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `device` | `dict` | Required | Appliance metadata. CommandList.list contains command records with CommandType and Parameters. Repeated calls can append duplicate options. |

**Returns** `None` — Builds mode lists and numeric limits from the command list.

<a name="energy"></a>

## Appliance · Energy

| Methods without parameters | Behavior |
| --- | --- |
| `Appliance.get_energy_kwh()`<br>`Appliance.get_energy_source()`<br>`Appliance.get_energy_last_update()` | Read total energy in kWh, the source (local or cloud) or the last update time. |
| `Appliance.get_energy_state()` | Return a state dictionary with the total, source and history. |

The local counter moves in steps of 0.1 kWh. While the appliance runs, `get_energy_kwh()` fills in the energy between two steps at the average rate of the last 3 steps. The value never decreases and stays below the next step. At each counter step, the value is exact again. When the appliance turns off, the tank is full, or two steps are more than 3 hours apart, the fill-in stops and the rate starts again. `get_energy_state()` stores the recent steps, so the fill-in continues after a restore.

### `async Appliance.async_update_energy(now=None, force_cloud=False)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `now` | `datetime.datetime / None` | `None` | Local reading time without timezone information. This also determines the cloud retry interval. None uses the current local time. |
| `force_cloud` | `bool` | `False` | Compatibility flag. Both values retain local priority and the cloud retry interval. True does not force a cloud request. |

**Returns** `bool` — True when the meter accepts data. Tries the local counter before the hourly cloud log.

### `Appliance.get_energy_log(now=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `now` | `datetime.datetime / None` | `None` | Reference time for the calculation as a local datetime without timezone information. None uses the current local time. |

**Returns** `list[tuple[str, float]]` — Returns 48 hourly keys and energy values in kWh, oldest first. Missing hours contain zero.

### `Appliance.get_energy_hour_kwh(back=0, now=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `back` | `int` | `0` | Number of hours before the hour containing now. Zero selects that hour and one selects the previous hour. Missing entries return zero. |
| `now` | `datetime.datetime / None` | `None` | Reference time for the calculation as a local datetime without timezone information. None uses the current local time. |

**Returns** `float / int` — Energy in kWh for the selected hour.

### `Appliance.get_energy_today_kwh(now=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `now` | `datetime.datetime / None` | `None` | Reference time for the calculation as a local datetime without timezone information. None uses the current local time. |

**Returns** `float` — Energy in kWh since local midnight on the specified date.

### `Appliance.restore_energy(energy_kwh=None, state=None)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `energy_kwh` | `float / int / None` | `None` | Saved nonnegative total in kWh. None supplies no separate total. The larger of this value and the state total applies. The meter never decreases. |
| `state` | `dict / None` | `None` | Saved dictionary from get_energy_state(). None restores only the supplied total. Source, counter and history are restored only if no source is set. |

**Returns** `bool` — True if the meter restored any data. The cumulative total never decreases.

### `Appliance.restore_energy_kwh(energy_kwh)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `energy_kwh` | `float / int` | Required | Saved nonnegative total in kWh. The meter accepts it only if the current reading is missing or lower. |

**Returns** `bool` — True if the meter restored any data. The cumulative total never decreases.

### `async Appliance.get_power_log(unit='hour', from_date=None, max_num=24)`

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `unit` | `str` | `'hour'` | Time unit for each record. Accepted values are 'hour', 'day' and 'month'. Other values raise ValueError. |
| `from_date` | `datetime.date / datetime.datetime / str / None` | `None` | Start date. None selects the current local date. Date objects use YYYY/MM/DD without the time. Strings pass through unchanged. |
| `max_num` | `int` | `24` | Maximum number of records to request in the selected unit. The library does not check the server limit. |

**Returns** `dict / None` — Returns the raw cloud response. An unavailable token or failed request can return None. Direct requests skip the meter's 300-second interval.
