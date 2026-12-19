# pypanasmart

[![PyPI](https://img.shields.io/pypi/v/pypanasmart)](https://pypi.org/project/pypanasmart/)
[![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)](https://pypi.org/project/pypanasmart/)
[![Tests](https://github.com/jrywu/pypanasmart/actions/workflows/tests.yml/badge.svg)](https://github.com/jrywu/pypanasmart/actions/workflows/tests.yml)
[![Downloads](https://img.shields.io/pypi/dm/pypanasmart)](https://pypi.org/project/pypanasmart/)
[![License](https://img.shields.io/github/license/jrywu/pypanasmart)](https://github.com/jrywu/pypanasmart/blob/main/LICENSE.md)

繁體中文 | [English](https://github.com/jrywu/pypanasmart/blob/main/docs/README.en.md)

Panasonic Smart App（IoT TW）的 Python 模組，本地控制家電，本地連結失敗時才改走雲端。

支援 CZ-T006、CZ-T007 外接模組與內建 Wi-Fi 的台灣機種。

- 本地控制，幾秒內反應
- 帳號選填，可掃描本地網路加入家電
- 支援模組回報的所有功能（ECONAVI、nanoeX、濾網提醒等）
- 每台家電的累計用電量

[PanaSMART](https://github.com/jrywu/PanaSMART) Home Assistant 整合基於本模組。

# 安裝方法

```
pip install pypanasmart
```

# 使用方法

### 只用本地控制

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

### 使用 Smart App 帳號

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

# 附錄

### 支援的裝置

| 裝置類型 | 實測機型 |
| ------- | ------- |
| 冷氣 | CS-UJ22BA2、CS-UJ36BA2、CS-UJ71BA2 |
| 除濕機 | F-Y24EX、F-YV34NNK |
| 空氣清淨機 | 未測試 |
| 全熱交換器 | 未測試 |
| 乾衣機 | 未測試 |
| 洗衣機（唯讀） | 未測試 |
| 冰箱 | 未測試 |
