# pypanasmart API 參考

[使用方法](../README.md) · [English](API.en.md)

版本 2.2.1。公開類別為 `PanaSmart` 與 `Appliance`（`PanasonicAppliance` 的別名）。`async` 表示非同步方法。

## 目錄

- [更新頻率與雲端請求限制](#rate-limits)
- [PanaSmart · 連線與探索](#connection)
- [PanaSmart · 家電清單](#appliance-list)
- [Appliance · 識別與狀態](#status)
- [Appliance · 家電控制](#controls)
- [Appliance · 機型功能](#features)
- [Appliance · 用電量](#energy)

<a name="rate-limits"></a>

## 更新頻率與雲端請求限制

每個 `PanaSmart` 實例分別計算以下限制。

- 本地模組可在 2 秒內重複使用整批讀取的結果。
- 未設定本地模組時，`async_update()` 在上次更新嘗試後的 300 秒內可直接傳回 True。這不代表已取得新資料。
- 每台家電第一次查詢雲端狀態時，開始計算 300 秒。前 30 秒可發出多筆請求。之後到第 300 秒前只使用快取。若缺少所需欄位，讀取可能失敗。
- `force=True` 可略過家電層的更新間隔，但仍受雲端限制。本地連線失敗後改用雲端也適用。控制指令可在此期間送出。
- 同一用戶端的雲端請求至少間隔 1 秒。收到 HTTP 429 後，暫停雲端請求 60 秒。
- `async_update_energy()` 的雲端查詢另計，每台家電至少間隔 300 秒。失敗也計入，`force_cloud=True` 無法略過限制。直接呼叫 `get_power_log()` 不經過這項檢查。

<a name="connection"></a>

## PanaSmart · 連線與探索

| 無參數方法 | 說明 |
| --- | --- |
| `PanaSmart.get_local_hosts()` | 傳回已設定本地位址的家電名稱與 IP 位址。 |

### `PanaSmart(debug=False, token_path=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `debug` | `bool` | `False` | 啟用除錯記錄。預設關閉。 |
| `token_path` | `str / os.PathLike / None` | `None` | 登入權杖快取檔案的完整路徑。None 使用系統暫存目錄下的 cptoken.json。父目錄須存在且可寫入。每個帳號應使用不同的私密檔案。 |

**傳回值** `PanaSmart` — 建立用戶端，尚未登入或探索家電。

### `async PanaSmart.async_init_local_only(networks=None, names=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `networks` | `Iterable[str] / None` | `None` | 要掃描的 IPv4 網段清單，使用 CIDR 前綴格式。None 從 Linux 的 /proc/net/route 讀取直連網段。檔案無法讀取時，自動清單為空。空清單不掃描。 |
| `names` | `dict[str, str] / None` | `None` | 模組 MAC 位址與家電顯示名稱的對照表。鍵為不含分隔符號的 12 位十六進位數字，忽略大小寫。None 使用自動名稱。 |

**傳回值** `list[Appliance]` — 以掃描結果取代目前清單，停用雲端控制。無可用家電時傳回空清單。

### `async PanaSmart.async_scan_local(networks=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `networks` | `Iterable[str] / None` | `None` | 要掃描的 IPv4 網段清單，使用 CIDR 前綴格式。None 從 Linux 的 /proc/net/route 讀取直連網段。檔案無法讀取時，自動清單為空。空清單不掃描。 |

**傳回值** `list[dict]` — 依 IP 排序，每筆含 host、mac、xml 和 register。更新探索快取，不建立家電物件。

### `async PanaSmart.async_login(username, password, session=None, host=PANASMARTHOST)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `username` | `str` | 必填 | Smart App 登入帳號。無可用權杖時用於驗證。 |
| `password` | `str` | 必填 | 該帳號的 Smart App 密碼。模組取得新權杖時使用。 |
| `session` | `aiohttp.ClientSession / None` | `None` | 雲端 HTTP 連線工作階段。呼叫端負責關閉自行傳入的工作階段。None 表示由模組建立。 |
| `host` | `str` | `PANASMARTHOST` | Smart App 伺服器主機名稱。PANASMARTHOST 的值為 ems2.panasonic.com.tw。 |

**傳回值** `list[Appliance]` — 登入並設定家電清單。帳密遭拒時引發 AuthError，無法取得清單時引發 CannotConnect。兩者都繼承 PanasonicError。

### `async PanaSmart.init(username, password, session=None, host=PANASMARTHOST)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `username` | `str` | 必填 | Smart App 登入帳號。無可用權杖時用於驗證。 |
| `password` | `str` | 必填 | 該帳號的 Smart App 密碼。模組取得新權杖時使用。 |
| `session` | `aiohttp.ClientSession / None` | `None` | 雲端 HTTP 連線工作階段。呼叫端負責關閉自行傳入的工作階段。None 表示由模組建立。 |
| `host` | `str` | `PANASMARTHOST` | Smart App 伺服器主機名稱。PANASMARTHOST 的值為 ems2.panasonic.com.tw。 |

**傳回值** `list[Appliance] / None` — 登入並設定家電清單。無法取得清單時傳回 None。

### `async PanaSmart.async_setup_local(hosts=None, arp=None, scan=False, networks=None, cloud_only=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `hosts` | `dict[str, str] / str / None` | `None` | 手動指定家電名稱或 GWID 對應的 IP 位址。字串格式為「鍵 = IP」，以逗號或換行分隔。依序優先採用 GWID、名稱、ARP 及掃描結果。None 表示無手動設定。 |
| `arp` | `dict[str, str] / None` | `None` | MAC 位址與 IP 位址的對照表。鍵為 12 位小寫十六進位數字，不含分隔符號。None 讀取 /proc/net/arp。空字典略過系統表。 |
| `scan` | `bool` | `False` | True 表示手動設定及 ARP 查找後仍有未配對模組時，才掃描指定網段。False 略過主動掃描。 |
| `networks` | `Iterable[str] / None` | `None` | 僅在 scan 為 True 且須掃描時使用的 IPv4 CIDR 網段清單。None 從 /proc/net/route 讀取直連網段。空清單不掃描。 |
| `cloud_only` | `Iterable[str] / None` | `None` | 本次設定不進行本地配對的 GWID 清單，忽略大小寫。None 不排除任何家電。此選項不會清除已綁定的位址。 |

**傳回值** `dict[str, str]` — 為已登入帳號的家電設定本地優先控制。傳回家電名稱與本地 IP 位址的對照表。

### `PanaSmart.set_local_host(gwid, host)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `gwid` | `str` | 必填 | 家電的閘道器識別碼，須與 get_gwid() 傳回的值完全相同。 |
| `host` | `str / None` | 必填 | 模組的本地 IP 位址。None 會移除對應，無須先驗證模組。 |

**傳回值** `None` — 新增、取代或移除指定模組的位址對應。

### `PanaSmart.set_cloud_control(enabled)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `enabled` | `bool` | 必填 | False 停用雲端狀態讀取及控制。True 允許已登入的家電使用雲端。本地探索建立的家電仍限本地使用。 |

**傳回值** `None` — 更新雲端控制設定。雲端用電記錄另行處理。

### `async PanaSmart.async_check_module(ip, mac)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `ip` | `str` | 必填 | 用來讀取模組 /device.xml 的本地 IP 位址。 |
| `mac` | `str / None` | 必填 | 預期的 MAC 位址，格式為 12 位小寫十六進位數字。None 僅檢查模組能否回應。 |

**傳回值** `bool` — 成功讀取模組資訊並符合指定條件時傳回 True。

### `async PanaSmart.async_resolve_local(arp=None, initial=False)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `arp` | `dict[str, str] / None` | `None` | MAC 位址與 IP 位址的對照表。鍵為 12 位小寫十六進位數字，不含分隔符號。None 讀取 /proc/net/arp。空字典略過系統表。 |
| `initial` | `bool` | `False` | True 會在找不到模組位址時記錄訊息。False 省略該訊息。此參數不會強制重新掃描。 |

**傳回值** `None` — 重新查找沒有對應位址或連續失敗至少三次的模組，並更新對應。

### `async PanaSmart.async_maintain_local(arp=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `arp` | `dict[str, str] / None` | `None` | MAC 位址與 IP 位址的對照表。鍵為 12 位小寫十六進位數字，不含分隔符號。None 讀取 /proc/net/arp。空字典略過系統表。 |

**傳回值** `bool` — 已執行位址查找時為 True。本地控制未啟用或距上次查找不足 600 秒時為 False。

### `async PanaSmart.async_add_unlisted(arp=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `arp` | `dict[str, str] / None` | `None` | MAC 位址與 IP 位址的對照表。鍵為 12 位小寫十六進位數字，不含分隔符號。None 讀取 /proc/net/arp。空字典略過系統表。 |

**傳回值** `list[Appliance]` — 用模組回應補齊雲端缺少的指令清單，傳回新增的家電。

<a name="appliance-list"></a>

## PanaSmart · 家電清單

`async_login()`、`init()` 和 `async_init_local_only()` 建立家電清單，`async_add_unlisted()` 加入雲端清單沒有的模組。本節的方法讀取或篩選這份清單。

| 無參數方法 | 說明 |
| --- | --- |
| `PanaSmart.get_all_appliances()` | 傳回目前的家電清單。初始化前傳回 None。 |

### `PanaSmart.get_appliance_by_name(name)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `name` | `str` | 必填 | 家電的完整顯示名稱，區分大小寫。 |

**傳回值** `Appliance / None` — 傳回第一台相符的家電。尚未初始化或查無結果時傳回 None。

### `PanaSmart.get_appliance_by_id(id)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `id` | `str` | 必填 | 與 get_id() 相同的識別碼，區分大小寫。目前為 GWID。 |

**傳回值** `Appliance / None` — 傳回第一台相符的家電。尚未初始化或查無結果時傳回 None。

### `PanaSmart.select_appliances(gwids)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `gwids` | `Iterable[str] / None` | 必填 | 要保留的 GWID，忽略大小寫。空清單會移除所有項目。None 保留目前清單，不會復原已移除的項目。 |

**傳回值** `list[Appliance] / None` — 取代目前清單並保留原順序。初始化前傳回 None。

<a name="status"></a>

## Appliance · 識別與狀態

| 無參數方法 | 說明 |
| --- | --- |
| `Appliance.get_name()`<br>`Appliance.get_model()`<br>`Appliance.get_device_type()`<br>`Appliance.get_area_id()` | 依序取得名稱、型號、裝置類型代碼及區域識別碼。 |
| `Appliance.get_id()`<br>`Appliance.get_gwid()` | 兩者目前都傳回閘道器識別碼（GWID）。 |
| `Appliance.get_local_host()`<br>`Appliance.get_connection()` | 前者傳回模組 IP 位址或 None。後者傳回 local、cloud 或 cloud (local failing)。 |
| `Appliance.get_status()` | 傳回快取的狀態字典。冷氣和除濕機以外的機型傳回空字典，請改讀個別功能。 |
| `Appliance.get_power()`<br>`Appliance.is_on()` | 取得快取的電源狀態，或判斷是否開機。 |
| `Appliance.get_operation_mode()`<br>`Appliance.get_preset_mode()`<br>`Appliance.get_fan_mode()`<br>`Appliance.get_swing_mode()` | 取得運轉模式、預設模式、風速或擺風設定。 |
| `Appliance.get_inside_temperature()`<br>`Appliance.get_outside_temperature()`<br>`Appliance.get_target_temperature()`<br>`async Appliance.get_temperatures()` | 讀取室內、室外或設定溫度（°C）。最後一項傳回含溫度、風速及擺風設定的快取字典。 |
| `Appliance.get_current_humidity()`<br>`Appliance.get_target_humidity()`<br>`Appliance.get_tank_full()` | 讀取目前濕度、設定濕度（%）或水箱滿水狀態。 |
| `Appliance.get_inside_temperature_average()`<br>`Appliance.get_outside_temperature_average()`<br>`Appliance.get_current_humidity_average()` | 傳回最近 10 次讀值的平均（取到小數一位）。還沒有讀值時傳回 None。 |
| `Appliance.get_samples_state(name)`<br>`Appliance.restore_samples(name, state, max_age=1800)` | 前者傳回某一數值最近的讀值，供重新啟動前保存；後者把保存的讀值放回平均。`name` 為 `inside_temperature`、`outside_temperature` 或 `humidity`。超過 `max_age` 秒的讀值不使用。 |
| `async Appliance.async_update_operation_mode()`<br>`async Appliance.async_update_fan_swing_mode()`<br>`async Appliance.async_update_temperatures()`<br>`async Appliance.async_update_humidity()` | 分別更新運轉模式、風速與擺風、溫度或濕度。 |

### `async PanaSmart.async_update(force=False)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `force` | `bool` | `False` | True 略過沒有本地模組時的 300 秒更新間隔。False 保留此間隔。兩者都受雲端狀態請求限制。 |

**傳回值** `list[bool]` — 按清單順序逐台更新並傳回各台結果。無家電時傳回空清單。

### `async Appliance.async_update(force=False)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `force` | `bool` | `False` | True 略過沒有本地模組時的 300 秒更新間隔。False 保留此間隔。兩者都受雲端狀態請求限制。 |

**傳回值** `bool` — 主要狀態讀取失敗時為 False。True 可能表示使用快取，個別功能仍可能更新失敗。

<a name="controls"></a>

## Appliance · 家電控制

| 無參數方法 | 說明 |
| --- | --- |
| `async Appliance.power_on()`<br>`async Appliance.power_off()` | 開機或關機後傳回電源狀態。 |
| `Appliance.get_operation_mode_list()`<br>`Appliance.get_preset_mode_list()`<br>`Appliance.get_fan_mode_list()`<br>`Appliance.get_swing_mode_list()`<br>`Appliance.get_fan_max_level()` | 查詢機型支援的選項及最高風速。非除濕機的預設模式清單為 None。 |
| `async Appliance.set_cooling_operation_mode()`<br>`async Appliance.set_dehumid_operation_mode()`<br>`async Appliance.set_auto_operation_mode()`<br>`async Appliance.set_heating_operation_mode()` | 分別設定冷房、除濕、自動或暖房模式。 |
| `Appliance.get_temp_min()`<br>`Appliance.get_temp_max()` | 取得目標溫度下限與上限（°C）。 |
| `Appliance.get_humidity_min()`<br>`Appliance.get_humidity_max()` | 取得目標相對濕度下限與上限（%）。 |

### `async Appliance.set_power(command)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `command` | `str` | 必填 | 目標電源狀態。僅接受小寫的 'on' 或 'off'。其他值不會送出電源指令。 |

**傳回值** `str` — 讀回的電源狀態。

### `async Appliance.set_operation_mode(command)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `command` | `str` | 必填 | 目標模式取自 get_operation_mode_list()。冷氣可用 off、cool、dry、fan、auto、heat 中機型支援的項目。除濕機使用 off 或 dry。非 off 值可能在驗證前就開機。 |

**傳回值** `str` — 傳回操作後的模式或設定。若指令未生效，可能仍為原值。

### `async Appliance.set_preset_mode(command)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `command` | `str` | 必填 | 除濕機預設模式的完整名稱，須與 get_preset_mode_list() 中的項目相同。不支援的名稱會保留原設定。 |

**傳回值** `str` — 傳回操作後的模式或設定。若指令未生效，可能仍為原值。

### `async Appliance.set_fan_mode(mode)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mode` | `str / int` | 必填 | 風速取自 get_fan_mode_list()。冷氣可指定自動風速或支援的數字等級。除濕機使用機型回報的名稱。不支援的值不會送出。 |

**傳回值** `str` — 傳回操作後的模式或設定。若指令未生效，可能仍為原值。

### `async Appliance.set_swing_mode(mode)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mode` | `str / int` | 必填 | 擺風設定取自 get_swing_mode_list()。冷氣使用 auto 或支援的數字位置。除濕機使用機型回報的名稱。不支援的值不會送出。 |

**傳回值** `str` — 傳回操作後的模式或設定。若指令未生效，可能仍為原值。

### `async Appliance.set_target_temperature(temperature)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `temperature` | `int` | 必填 | 目標溫度（°C）。低於 get_temp_min() 或高於 get_temp_max() 時，改用對應的界限值。 |

**傳回值** `int` — 讀回的設定溫度（°C）。

### `async Appliance.set_target_humidity(humidity)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `humidity` | `int / float` | 必填 | 目標相對濕度（%）。依 get_humidity_min() 與 get_humidity_max() 限制範圍，再取整數並捨入至最接近的 5 個百分點。 |

**傳回值** `int` — 讀回的設定相對濕度（%）。

<a name="features"></a>

## Appliance · 機型功能

每種家電類型有固定的功能表。`get_features()` 依模組的 REGISTER 回應篩選這份表：模組有列出的服務才保留，需要寫入的功能還須可寫入。探索時若讀到 REGISTER，會交給家電使用；否則家電在第一次 `async_update_features()` 時向模組讀取。沒有 REGISTER 時，改用指令清單，只提供可寫入的功能。

| 無參數方法 | 說明 |
| --- | --- |
| `Appliance.get_features()` | 傳回此機型支援的 Feature 物件清單。 |
| `async Appliance.async_update_features()` | 更新功能值。若已設定本地模組，讀取失敗時不會改向雲端查詢這些功能。 |
| `async Appliance.async_load_register()` | 讀取或沿用模組功能表。已取得服務資料時傳回 True。 |

### `Appliance.get_feature(key)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `key` | `str` | 必填 | 該機型的功能識別字，須與 Feature.key 完全相同。 |

**傳回值** `Feature / None` — 傳回第一個相符的功能物件，查無結果時傳回 None。

### `Appliance.get_feature_value(feature)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `feature` | `Feature` | 必填 | 由這台家電的 get_features() 或 get_feature() 取得的功能物件。此方法不接受功能鍵字串。 |

**傳回值** `bool / int / float / str / None` — 傳回解碼後的快取值。缺少資料時可能為 None。

### `Appliance.get_feature_raw(feature)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `feature` | `Feature` | 必填 | 由這台家電的 get_features() 或 get_feature() 取得的功能物件。此方法不接受功能鍵字串。 |

**傳回值** `int / None` — 傳回未解碼的快取服務值。沒有讀值時傳回 None。

### `Appliance.get_feature_options(feature)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `feature` | `Feature` | 必填 | 選單型功能物件。可用選項取決於該機型的功能表及指令清單。 |

**傳回值** `list[tuple[int, str]]` — 每筆包含可寫入的整數代碼與顯示標籤。

### `Appliance.get_feature_range(feature)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `feature` | `Feature` | 必填 | 數值型功能物件。模組回報的上限可能縮小可用範圍。 |

**傳回值** `tuple` — 傳回數值下限及上限。

### `async Appliance.async_set_feature(feature, value=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `feature` | `Feature / str` | 必填 | 可寫入的功能物件或其識別字。字串會比對此機型中第一個同名且可寫入的功能。 |
| `value` | `bool / int / float / None` | `None` | 開關用布林值。數值型功能依比例換算並四捨五入至整數。選單使用 get_feature_options() 的原始整數代碼。按鈕忽略此參數。僅按鈕可安全省略，開關傳入 None 會關閉。 |

**傳回值** `bool` — 家電接受指令時傳回 True 並更新快取。功能不存在或唯讀時引發 ValueError。無法轉換的值可能引發 TypeError 或 ValueError。

### `Appliance.set_register(register)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `register` | `dict / None` | 必填 | 模組 REGISTER 回應。services 欄位保存服務代碼與功能資料的對照表。None 或缺少 services 時保留原設定。 |

**傳回值** `None` — 儲存模組提供的服務資料，供功能查詢使用。

### `Appliance.setup_command_list(device)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `device` | `dict` | 必填 | 初始化用的裝置資料。CommandList.list 包含各指令的 CommandType 與 Parameters。重複呼叫可能重複加入選項。 |

**傳回值** `None` — 從指令清單建立模式選項及數值上下限。

<a name="energy"></a>

## Appliance · 用電量

| 無參數方法 | 說明 |
| --- | --- |
| `Appliance.get_energy_kwh()`<br>`Appliance.get_energy_source()`<br>`Appliance.get_energy_last_update()` | 取得累計用電量（kWh）、資料來源（local 或 cloud）或最後更新時間。 |
| `Appliance.get_energy_state()` | 傳回含累計值、來源與歷史記錄的狀態字典。 |

本地計數器每 0.1 kWh 跳一次。家電運轉時，`get_energy_kwh()` 依最近 3 次跳動的平均速率補上兩次跳動之間的用量。數值只增不減，停在下一次跳動之前；計數器跳動時回到實際值。家電關機、水箱滿水，或兩次跳動相隔超過 3 小時，就停止補值，平均速率重新計算。`get_energy_state()` 保存最近的跳動，還原後補值繼續。

### `async Appliance.async_update_energy(now=None, force_cloud=False)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `now` | `datetime.datetime / None` | `None` | 讀值的本地時間，同時用來計算雲端查詢間隔。請使用不含時區資訊的時間。None 使用目前本地時間。 |
| `force_cloud` | `bool` | `False` | 為相容舊版而保留。True 與 False 都優先讀取本地計數器，且無法略過雲端查詢間隔。 |

**傳回值** `bool` — 取得有效資料並更新電表時為 True。優先讀取本地計數器，必要時查詢雲端每小時記錄。

### `Appliance.get_energy_log(now=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `now` | `datetime.datetime / None` | `None` | 計算時段的本地基準時間，不含時區資訊。None 使用系統目前的本地時間。 |

**傳回值** `list[tuple[str, float]]` — 傳回最近 48 小時的時段與用電量（kWh），由舊到新。缺少的時段以 0 表示。

### `Appliance.get_energy_hour_kwh(back=0, now=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `back` | `int` | `0` | 從 now 所在的小時往前推算的小時數。0 為當前小時，1 為上一小時。找不到資料時傳回 0。 |
| `now` | `datetime.datetime / None` | `None` | 計算時段的本地基準時間，不含時區資訊。None 使用系統目前的本地時間。 |

**傳回值** `float / int` — 指定小時的用電量（kWh）。

### `Appliance.get_energy_today_kwh(now=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `now` | `datetime.datetime / None` | `None` | 計算時段的本地基準時間，不含時區資訊。None 使用系統目前的本地時間。 |

**傳回值** `float` — 自指定日期本地午夜起累計的用電量（kWh）。

### `Appliance.restore_energy(energy_kwh=None, state=None)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `energy_kwh` | `float / int / None` | `None` | 先前保存的非負累計用電量（kWh）。None 略過此值。若 state 也含累計值，採用較大者，且不降低現有讀值。 |
| `state` | `dict / None` | `None` | get_energy_state() 傳回的狀態字典。None 僅處理累計值。只有尚未設定資料來源時才還原來源、計數器與歷史記錄。 |

**傳回值** `bool` — 還原任何資料時傳回 True。累計用電量不會減少。

### `Appliance.restore_energy_kwh(energy_kwh)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `energy_kwh` | `float / int` | 必填 | 先前保存的非負累計用電量（kWh）。只有在尚無讀值或新值較大時才更新。 |

**傳回值** `bool` — 還原任何資料時傳回 True。累計用電量不會減少。

### `async Appliance.get_power_log(unit='hour', from_date=None, max_num=24)`

| 參數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `unit` | `str` | `'hour'` | 每筆用電量的時間單位。可用 'hour'、'day' 或 'month'。其他值會引發 ValueError。 |
| `from_date` | `datetime.date / datetime.datetime / str / None` | `None` | 查詢起始日期。None 使用本地當天日期。日期物件轉成 YYYY/MM/DD，忽略時間。字串直接傳給伺服器。 |
| `max_num` | `int` | `24` | 向雲端要求的記錄數上限，單位由 unit 指定。模組不檢查伺服器的上限。 |

**傳回值** `dict / None` — 直接傳回雲端原始回應。無可用權杖或請求失敗時可能為 None。此方法不套用電表的 300 秒查詢間隔。
