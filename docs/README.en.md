# pypanasmart

[![PyPI](https://img.shields.io/pypi/v/pypanasmart)](https://pypi.org/project/pypanasmart/)
[![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)](https://pypi.org/project/pypanasmart/)
[![Tests](https://github.com/jrywu/pypanasmart/actions/workflows/tests.yml/badge.svg)](https://github.com/jrywu/pypanasmart/actions/workflows/tests.yml)
[![Downloads](https://img.shields.io/pypi/dm/pypanasmart)](https://pypi.org/project/pypanasmart/)
[![License](https://img.shields.io/github/license/jrywu/pypanasmart)](https://github.com/jrywu/pypanasmart/blob/main/LICENSE.md)

[繁體中文](https://github.com/jrywu/pypanasmart/blob/main/README.md) | English

Python module for the Panasonic Smart App (IoT TW). It controls appliances locally and falls back to the cloud only when the local connection fails.

Works with Taiwan models that use the CZ-T006 or CZ-T007 module or built-in Wi-Fi.

- Local control that responds within seconds
- Optional account. pypanasmart finds appliances by scanning the local network
- Every feature the module reports (ECONAVI, nanoeX, filter alert and more)
- Cumulative energy per appliance

The [PanaSMART](https://github.com/jrywu/PanaSMART) Home Assistant integration is based on this module.

# Installation

```
pip install pypanasmart
```

# Usage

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

```python
import aiohttp
from pypanasmart import PanaSmart

async with aiohttp.ClientSession() as session:
    api = PanaSmart(token_path="/path/to/token.json")
    await api.async_login("user", "password", session)
    await api.async_setup_local(scan=True)
    ac = api.get_appliance_by_name("LivingRoom")
    await ac.async_set_feature("econavi", True)
```

# Appendix

### Supported devices

| Device type | Tested on |
| ----------- | --------- |
| Air conditioner | CS-UJ22BA2, CS-UJ36BA2, CS-UJ71BA2 |
| Dehumidifier | F-Y24EX, F-YV34NNK |
| Air purifier | not tested |
| ERV | not tested |
| Clothes dryer | not tested |
| Washing machine (read only) | not tested |
| Refrigerator | not tested |
