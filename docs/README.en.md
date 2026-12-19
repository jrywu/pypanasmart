# pypanasmart

[![PyPI](https://img.shields.io/pypi/v/pypanasmart)](https://pypi.org/project/pypanasmart/)
[![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)](https://pypi.org/project/pypanasmart/)
[![Tests](https://github.com/jrywu/pypanasmart/actions/workflows/tests.yml/badge.svg)](https://github.com/jrywu/pypanasmart/actions/workflows/tests.yml)
[![Downloads](https://img.shields.io/pypi/dm/pypanasmart)](https://pypi.org/project/pypanasmart/)
[![License](https://img.shields.io/github/license/jrywu/pypanasmart)](https://github.com/jrywu/pypanasmart/blob/main/LICENSE.md)

[繁體中文](https://github.com/jrywu/pypanasmart/blob/main/README.md) | English

Python module for the Panasonic Smart App (IoT TW). It controls appliances locally and falls back to the cloud only when the local connection fails.

Works with Taiwan models that use the CZ-T006 or CZ-T007 module or built-in Wi-Fi.

- **Local Appliance Control**<br>
  Control appliances directly over your local network.
- **Local Appliance Status**<br>
  Get real-time appliance status updates without frequent cloud requests that could trigger account restrictions.
- Optional account. pypanasmart finds appliances by scanning the local network
- Every feature the module reports (ECONAVI, nanoeX, filter alert and more)
- Cumulative energy per appliance

The [PanaSMART](https://github.com/jrywu/PanaSMART) Home Assistant integration is based on this module.

# Installation

Use pip or uv to install the package in an active virtual environment.

### pip

```sh
pip install pypanasmart
```

### uv

```sh
uv pip install pypanasmart
```

# Usage

[API reference](https://github.com/jrywu/pypanasmart/blob/main/docs/API.en.md) covers network selection, cloud rate limits, appliance controls and energy data.

### Local control only

```python
import asyncio
from pypanasmart import PanaSmart

async def main():
    api = PanaSmart()
    appliances = await api.async_init_local_only(["192.168.1.0/24"])
    for a in appliances:
        await a.async_update()
        print(a.get_name(), a.get_model(), a.get_local_host(), a.get_status())

asyncio.run(main())
```

### With a Smart App account

`token_path` specifies where to save the Smart App login token. The module creates the file after the first successful login and reuses it for subsequent logins. The default is `cptoken.json` in the system temporary directory.

Do not publish or share this file.

```python
import asyncio
import aiohttp
from pypanasmart import PanaSmart

async def main():
    async with aiohttp.ClientSession() as session:
        api = PanaSmart(token_path="/path/to/token.json")
        await api.async_login("user", "password", session)
        await api.async_setup_local(scan=True)
        ac = api.get_appliance_by_name("LivingRoom")
        if ac is not None and ac.get_feature("econavi") is not None:
            await ac.async_set_feature("econavi", True)

asyncio.run(main())
```

# Appendix

### Supported appliances

| Appliance type | Tested on |
| ----------- | --------- |
| Air conditioner | CS-UJ22BA2, CS-UJ36BA2, CS-UJ71BA2 |
| Dehumidifier | F-Y24EX, F-YV34NNK |
| Air purifier | not tested |
| ERV | not tested |
| Clothes dryer | not tested |
| Washing machine (read only) | not tested |
| Refrigerator | not tested |
