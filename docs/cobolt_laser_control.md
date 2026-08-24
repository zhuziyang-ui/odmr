# Cobolt Samba Python 调控

**型号**：`0532-05-01-0500-700`（532 nm / 500 mW / USB / CE+CDRH）  
**分支用途**：可直接用 grok build / git 拉到本机，与现有 NV 控制台合并。  
**协议**：官方 05-01 ASCII（115200 8N1，命令以 CR 结束）。不强制安装 `pycobolt`。

## 能做什么

- 扫描串口（含 `SIM` 模拟口）
- 连接 / 断开（断开时关光）
- 开光 `@cob1`、关光 `l0`
- 设功率（mW，默认上限 500）
- 恒功率 / 恒流
- 读联锁、故障、LED、内测功率、工作小时

无真机时用 **模拟模式**（`port=SIM` 或 `simulate=true`），协议与真机相同。

## 页面与 API

| 入口 | 作用 |
| --- | --- |
| `/device` | 扫描并连接激光 |
| `/laser` | 开关、功率、模式、故障 |
| `GET /api/instruments/laser/discover` | 串口列表 |
| `POST /api/instruments/laser/connect` | 连接 |
| `POST /api/instruments/laser/config` | 调控 |
| `GET /api/instruments/laser/status` | 状态 |
| `GET /api/instruments/dashboard` | 现有仪表盘多了 `laser` |

连接体例如：

```json
{
  "port": "SIM",
  "simulate": true,
  "max_power_mw": 500,
  "model": "0532-05-01-0500-700"
}
```

真机把 `port` 换成 `COM5` 或 `/dev/ttyUSB0`，并设 `"simulate": false`。Windows 10/11 插控制器 mini-USB 后一般自动出 COM。不要和 Cobolt Monitor 同时占同一个口。

## 只写 Python、不走网页

```python
from backend.app.services.cobolt_laser import CoboltLaserController

laser = CoboltLaserController(max_power_mw=500)
laser.connect(port="COM5", simulate=False)  # 或 port="SIM", simulate=True
laser.set_power_mw(80)
laser.turn_on()
print(laser.status().as_dict())
laser.turn_off()
laser.disconnect()
```

命令行：

```bat
python scripts/cobolt_cli.py --simulate status
python scripts/cobolt_cli.py --simulate --power 80 --on
python scripts/cobolt_cli.py --port COM5 --power 50 --on
```

## 本机合并

1. 拉这个分支。
2. `pip install -r requirements.txt`（新增 `pyserial`）。
3. 启动原有后端 / 前端；设备页应出现 Cobolt 卡片，侧栏有「激光设置」。
4. 先 SIM 联调，再改真机 COM 口。

CDRH：联锁断开后先清故障，再拨钥匙，才能再次开光。Class 4，必须护目镜和快门。
