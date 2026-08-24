# 532 nm 绿光激光器 Python 远程调控调研

**仓库**：NV Measurement Console  
**分支**：`cursor/laser-python-control-research-df65`  
**日期**：2026-08-24  
**对象**：

| 型号 | 厂商 | 产品线 |
| --- | --- | --- |
| **MGL-U-532** | 长春新产业光电技术有限公司（CNI Laser） | MGL-U 系列（500–570 nm）全固态 CW |
| **0532-05-01-0500-700** | Cobolt AB / HÜBNER Photonics | Cobolt 05-01 Series，产品名 **Samba™** |

**结论先看：**

| 问题 | CNI MGL-U-532 | Cobolt 0532-05-01-0500-700 |
| --- | --- | --- |
| 官方 Python SDK？ | **没有公开官方 Python 包** | **有**：`pycobolt`（GitHub 官方仓） |
| 官方上位机？ | 随 RS232 选配提供 Windows「RS-232 设置文件 / 系统接口说明」，官网不公开下载 | **有**：Cobolt Monitor™ |
| 官方协议是否公开？ | 不公开；需向 CNI 索取《RS-232 System interface operation instructions》 | **公开**：ASCII 串口命令，写入手册 |
| 需要什么驱动？ | 电源侧是 RS232；PC 端只需 USB–串口适配器驱动。激光器本身没有独立 USB 驱动 | 配置码 `700` 为 USB。Windows 10/11 自动识别为虚拟 COM；Win8 及更早需装 Cobolt USB 驱动 |
| 本仓库现状 | 未接入激光器 | 未接入激光器 |

本仓库当前只接锁相（LabOne / `zhinst-toolkit`）和微波源（Keysight / `pyvisa`），见 `backend/app/services/instrument_manager.py`。激光开光、功率设定目前不在控制闭环里。

---

## 1. 两台机器分别是什么

### 1.1 CNI MGL-U-532

官方数据手册：[MGL-U Series (500–570 nm)](https://cnilaser.com/PDF/MGL-U%20Series%20(500-570nm).pdf)

| 项 | 规格（手册） |
| --- | --- |
| 波长 | 532 ± 1 nm |
| 模式 | CW，TEM00，\(M^2 < 1.2\) |
| 功率档 | 1–500 mW 或 1000–1500 mW（订货时选定） |
| 稳定性 | <2% / <1% / 可选 <0.5%（rms，4 h，±3 °C） |
| 预热 | < 5 min |
| 调制（选配） | TTL / Analog；DC–1 kHz、1–10 kHz、10–30 kHz |
| 电源（AC 100–240 V） | **PSU-H-FDA** / **PSU-H-LED** / **PSU-SR** |
| 电源（12 V DC） | PSU-SR-OEM |

手册脚注是关键：

- **PSU-H-FDA**：固定输出功率。
- **PSU-H-LED / PSU-SR**：功率可调 10–100%；**RS232 控制为选配**。

也就是说：**不是每一台 MGL-U-532 都能用电脑调功率**。出厂电源如果是 FDA 固定功率版，软件只能做到（最多）联锁/开关层面，功率旋钮不存在。中文官网「高稳定性激光器」页写明：带 RS232 时可用电脑控制开关光与功率输出，见 [cnilaser.com 高稳定性激光器](https://cnilaser.com/C-High-Stability-Laser.htm)。

激光头尺寸约 142.5 × 60 × 50 mm，需加散热片（可选 TC-04-FS）。

### 1.2 Cobolt 0532-05-01-0500-700

这是 **Cobolt Samba™ 05-01**，不是 05-iE 一体机。料号按手册拆开：

```text
WWWW – 05 – 01 – PPPP – CCCC
 0532    05    01    0500    700
  │              │     │      └── 控制器配置
  │              │     └── 标称功率 500 mW
  │              └── 05-01 系列（激光头 + 外置 Gen 5b 控制器）
  └── 波长 532 nm（空气中 532.1 ± 0.3 nm）
```

配置码 `700`（官方 datasheet / 手册）：

| 码 | 含义 |
| --- | --- |
| 500 | Gen 5b，RS-232，CE / CDRH |
| 600 | Gen 5b，RS-232，OEM |
| **700** | **Gen 5b，USB，CE / CDRH** |
| 800 | Gen 5b，USB，OEM |
| 1100 / 1200 | 05-iE 一体电子学（本料号不是这个） |

因此这台是：

- 532 nm 单频 DPSS，标称 **500 mW**
- **Class 4**（532 nm ≥ 500 mW）
- **USB 数据口**（控制器 mini-B）
- **CE / CDRH**：带钥匙开关、联锁、发射指示
- 外置 Gen 5b 控制器 + 原厂 15 V / 6 A 电源
- 线宽手册给 < 1 MHz（更新 datasheet 写 < 500 kHz），相干长度长，适合干涉 / 精密光学；NV ODMR 泵浦通常不要求单频，但功率稳定性和噪声很好

产品页：[Cobolt 05-01 Series](https://hubner-photonics.com/products/lasers/single-frequency-lasers/05-01-series/)  
手册（2025-04）：[D0106-R Manual](https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf)  
Datasheet：[D0350](https://hubner-photonics.com/wp-content/uploads/2014/10/D0350-N_Datasheet-Cobolt-05-01-Series.pdf)

整机四件套：激光头、控制器、1 m HD-Sub 26 针电缆、15 VDC / 6 A 电源。头必须装在热阻 < 0.2 K/W 的散热上。

---

## 2. 官方 Python 是否存在

### 2.1 Cobolt：有官方 Python，而且手册点名 GitHub

手册原文要求用 C++ / Python 集成时去 [github.com/cobolt-lasers](https://github.com/cobolt-lasers)。官方仓如下。

| 资源 | 地址 | 用途 |
| --- | --- | --- |
| **pycobolt**（官方 SDK） | https://github.com/cobolt-lasers/pycobolt | Python ≥ 3.10，依赖 `pyserial>=3.5`，当前 `setup.cfg` 版本 **0.2.2** |
| **samples**（官方示例） | https://github.com/cobolt-lasers/samples | `hello_laser`：枚举 COM、认 Cobolt、读序列号；Python 与 C++ |
| **Micromanager** | https://github.com/cobolt-lasers/Micromanager | 显微软件适配（主测 06-01 / Skyra） |
| 下载页（GUI / USB 驱动 / LabVIEW） | https://hubner-photonics.com/downloads/ | Cobolt Monitor、USB 驱动、LabVIEW 2012/2021 |

**不在 PyPI。** 不要 `pip install cobolt`：PyPI 上的 [`cobolt`](https://pypi.org/project/cobolt/) 是无关的 `cobalt.tools` 包装。

安装官方包：

```bash
python -m pip install "pyserial>=3.5"
python -m pip install git+https://github.com/cobolt-lasers/pycobolt.git
```

`pycobolt` 对 05-01 / Samba 走基类 `CoboltLaser`（旧 ASCII 命令）。子类 `Cobolt06` / `Cobolt06MLD` / `Cobolt06DPL` 只匹配料号里带 `-06-` 的机器，**本料号 0532-05-01-… 不会被重分类**。

基类已覆盖本机常用操作：

| 方法 | 底层命令 | 说明 |
| --- | --- | --- |
| `CoboltLaser(port="COMx")` 或 `serialnumber=` | 打开 115200 串口 | 也可用 `list_lasers()` 扫描 |
| `turn_on()` | `@cob1` | 走自动启动 / 预热（约 60 s 恒流暖机） |
| `turn_off()` | `l0` | 关光 |
| `is_on()` | `l?` | 开/关状态 |
| `set_power(mW)` / `get_power()` | `p` / `pa?` | 设定与实测功率；SDK 用 **mW**，线上是 **W** |
| `constant_power()` / `constant_current()` | `cp` / `ci` | 恒功率 / 恒流 |
| `interlock()` | `ilk?` | 0 闭合，1 断开 |
| `get_fault()` / `clear_fault()` | `f?` / `cf` | 故障与清除 |
| `get_ophours()` | `hrs?` | 运行小时 |
| `send_cmd(...)` | 任意手册命令 | 命令以 `\r` 结尾 |

最小示例（官方 README + 源码语义）：

```python
import pycobolt

laser = pycobolt.CoboltLaser(port="COM5")  # 或 serialnumber="........"
print(laser)                 # 序列号 / 型号 / 波长
print(laser.interlock())     # 先确认联锁闭合
laser.turn_on()              # 钥匙已在 ON，且 CDRH 允许软件启动时
laser.set_power(200)         # 200 mW；勿超标称 500 mW
print(laser.get_power())     # 实测 mW
laser.turn_off()
laser.disconnect()
```

不用 SDK、只用 `pyserial` 也可以，这是官方 `samples/hello_laser` 的路径。串口参数见第 3.2 节。

第三方备选（非官方，但协议相同）：

- [`pylablib.devices.Hubner.Cobolt`](https://pylablib.readthedocs.io/en/stable/devices/Hubner.html)（文档写明在 06-01 USB 上测过；05-01 命令兼容）
- 若干实验室自研封装（如 PyHardwareLibrary 的 `CoboltDevice`）

官方 GUI：**Cobolt Monitor™**。下载页当前主推 **6.2.0.0**（2025-06，兼容全部新 Cobolt）；若老 05-01 / Gen 5b 连不上，用同页的 **「Cobolt Monitor software gen. 5b」**。依赖 Microsoft **.NET 4.7.2**。可同时挂多台 USB / RS232 激光器。

官方 LabVIEW：下载页提供 2012 与 2021 两套驱动包。

### 2.2 CNI MGL-U-532：没有公开官方 Python

检索范围（2026-08-24）：

- CNI 官网产品 / 支持 / 电源页（[support.htm](https://www.cnilaser.com/support.htm)、[电源](http://cnilaser.com/C-Laser-Power-Supply.htm)）
- 公开 PDF：MGL-U 手册、PSU-III-LCD / PSU-H-LED / PSU-H-FDA 操作说明
- GitHub / PyPI：无 `cni-laser`、`cnilaser`、`mgl-u` 一类官方包
- 社区仓库里叫 “CNI Laser” 的 Python 代码，实际是 **CNI 光谱仪 Aurora 4000 的 DLL**（`SpectrometersControlLTG.dll`），与 MGL-U 激光头无关

官方能确认的软件路径只有：

1. **选配 RS232** 后，CNI 提供 Windows「RS-232 set up file」和《RS-232 System interface operation instructions》。
2. PSU-III-LCD 手册写明：先装该设置文件；**仅在激光关闭时**与上位机建链；电源菜单切到 RS-232 工作模式后，才接受软件控制。
3. 电源页对 PSU-SR / PSU-A-D 的描述是：「集成 RS232 选项，提供通信协议」「连接电脑控制激光功率及监控工作状态」。协议 **不挂在公开下载区**，由随货资料或 `sales@cnilaser.com` 提供。

因此：

- **没有** 类似 `pycobolt` 的官方 Python SDK。
- **有** 官方 Windows 上位机（随 RS232 选配），不是开源、不是 pip 包。
- Python 侧只能：向 CNI 要协议 → 用 `pyserial`（或本仓库已有的 `pyvisa` 串口后端）自己发命令。
- 若电源是 **PSU-H-FDA 固定功率**，软件调功率这条路不存在。

需要向 CNI 确认的三件事（订货单 / 铭牌即可）：

1. 实际电源型号是 PSU-H-FDA、PSU-H-LED 还是 PSU-SR？
2. 是否购买了 **RS232 选配**？DB9 是否在电源后面板上？
3. 随箱是否有「RS-232 设置文件」光盘/压缩包和接口说明书？

联系：`sales@cnilaser.com`，+86-431-85603799；科研线 0431-87020257。

---

## 3. 驱动与物理接口

### 3.1 CNI：驱动清单

| 层级 | 要不要装 | 说明 |
| --- | --- | --- |
| 激光器专用 USB 驱动 | **不需要** | 头和电源都不是 USB HID/CDC 设备 |
| USB–RS232 适配器驱动 | **需要**（PC 无原生 COM 时） | FTDI / CH340 / CP210x 等，装适配器厂商驱动，出现 `COMx` |
| CNI「RS-232 设置文件」 | **官方上位机需要** | 手册点名；Python 自写协议时可不装 |
| Python 库 | `pyserial` | 本仓库尚未列入 `requirements.txt`；`pyvisa` 也能开 `ASRL` 资源 |
| TTL / Analog 调制 | 无驱动 | 选配 BNC；Local/Remote 拨杆切到 Remote。这是硬件调光，不是 Python |

典型链路：

```text
PC USB ──► USB–RS232 适配器 ──► DB9 直连/交叉线 ──► PSU-H-LED / PSU-SR 后面板 RS232
                                                      │
                                                      └── 电源线 ──► MGL-U-532 激光头
```

波特率、校验、帧格式 **以随箱《RS-232 接口说明》为准**，公开网页没有给出 MGL-U 的命令表。实验室里同类 CNI 电源常见 9600 8N1，**不能当成官方值写进控制代码**。

硬件替代（即使没有 RS232）：

- 前面板旋钮：10–100% 功率（LED/SR）
- 钥匙 + 主电源：开关光
- 选配 TTL：数字开关
- 选配 Analog 0–5 V：模拟调功率（手册要求恒流模式）

### 3.2 Cobolt 0532-05-01-0500-700：驱动清单

配置 `700` = **USB + CE/CDRH**。数据口在 **控制器** 的 USB mini-B，不是激光头（头上的 USB 标注为出厂用，手册写 DO NOT USE）。

| 操作系统 | USB 驱动 |
| --- | --- |
| **Windows 10 / 11** | **不用装** Cobolt 驱动。系统认成串口设备，分配 `COMx` |
| Windows 8 / 7 / Vista / XP | 必须装官网签名驱动，否则设备管理器里是「Cobolt Laser Driver」感叹号 |
| Linux | 一般是 USB CDC ACM（`/dev/ttyACM*` 或 `ttyUSB*`）；权限加入 `dialout` |
| 若有人用 RS232 转接头 | **不要**装 Cobolt USB 驱动，只装转接头自己的驱动 |

驱动与 GUI 下载：<https://hubner-photonics.com/downloads/>  
Win7/XP 安装说明 PDF：<https://hubner-photonics.com/wp-content/uploads/2014/11/Installing-the-Cobolt-USB-Laser-Device-Driver-on-a-Windows-7-or-Windows-XP-Machine.pdf>

官方串口参数（05-01 手册 §6.2 / 新版 §8.2）：

| 参数 | 值 |
| --- | --- |
| 波特率 | **115200** |
| 数据位 | 8 |
| 校验 | 无 |
| 停止位 | 1 |
| 命令结束 | **CR**（`\\r`） |
| 应答结束 | CR 或 CR+LF（手册版本略有出入） |
| 命令大小写 | 区分大小写 |
| 参数分隔 | 单个空格 |
| 成功写命令 | 回 `OK` |
| 非法命令 | `Syntax error: illegal command` |
| 设备是否主动上报 | 否，只应答 |

05-01 常用命令（手册表；CDRH 机钥匙必须在 ON）：

| 命令 | 作用 | 返回 |
| --- | --- | --- |
| `l?` | 开关状态 | `0` / `1` |
| `@cob1` | 强制走预热后开光 | `OK` |
| `l0` | 关光 | `OK` |
| `p` / `p?` | 设定 / 读设定功率（**W**） | `OK` / 浮点 |
| `pa?` | 读实测功率（W） | 浮点 |
| `cp` / `ci` | 恒功率 / 恒流 | `OK` |
| `slc` / `i?` | 设 / 读驱动电流（A） | |
| `ilk?` | 联锁 | `0` 闭合，`1` 断开 |
| `f?` | 故障 | `0` 无；`1` 温度；`3` 联锁开；`4` 恒功率故障 |
| `cf` | 清故障 | 联锁曾断开后：`cf` 再 `@cob1`。CDRH 机只能拨钥匙重启 |
| `sn?` / `hrs?` | 序列号 / 小时数 | 字符串 |

纯 `pyserial` 示例（与官方 samples 同一路径，不依赖 `pycobolt`）：

```python
import serial

ser = serial.Serial("COM5", 115200, timeout=1)
ser.write(b"sn?\r")
print(ser.readline())   # 序列号
ser.write(b"ilk?\r")
print(ser.readline())   # 0 = 联锁 OK
ser.close()
```

CDRH（本机 `700`）还要注意：

- 钥匙 OFF 时软件不能出光。
- 联锁 jumper（控制器 Molex 1–2）必须短接或接到实验室联锁回路。
- 手册：OEM 的 Direct Input（5 V 开关）**不提供给 CDRH 机**，也不能当联锁用。
- 不要在 Cobolt Monitor 仍显示 Connected 时拔 USB。

---

## 4. 对照与选型建议

```text
                    官方 Python          驱动负担              协议透明度         本仓库接入成本
CNI MGL-U-532       无公开 SDK           USB–串口芯片驱动      需向厂家要文档      高（先确认电源/选配）
Cobolt 05-01-500    pycobolt 官方        Win10/11 即插即用     手册全文公开        低（串口 + 现成 SDK）
```

对 NV / ODMR 泵浦（本仓库的锁相 + 微波扫频）：

1. **只要远程开光、读功率、设功率**：优先 Cobolt。`pycobolt` 可直接挂进 `InstrumentManager`，风格接近现有微波 `pyvisa` 会话。
2. **实验室已有 MGL-U-532**：先看电源铭牌。LED/SR + RS232 选配 → 向 CNI 要协议后用 `pyserial` 写薄封装。FDA 固定功率 → 只能钥匙/TTL，不必做 Python 功率环。
3. **不要**把 CNI 光谱仪 DLL 方案套到这台绿光头上。
4. 两台都是可见 Class 3B/4 绿光。软件默认应关光、功率从低往上、联锁失败禁止 `turn_on`。

与当前仪器栈的关系：

| 现有 | 库 | 接口 |
| --- | --- | --- |
| 苏黎世锁相 | `zhinst-toolkit` | LabOne 服务器 |
| 微波源 | `pyvisa` | TCPIP VISA |
| **Cobolt（建议）** | `pycobolt` 或 `pyserial` | USB 虚拟 COM，115200 |
| **CNI（若具备 RS232）** | `pyserial`（自写） | USB–RS232，参数待厂家确认 |

`requirements.txt` 目前没有 `pyserial` / `pycobolt`。要做接入再加依赖；本分支只做调研，不改运行时代码。

---

## 5. 建议的下一步（未实施）

1. 现场核对两台铭牌：CNI 电源型号与是否有 DB9；Cobolt 控制器是否 mini-B USB、钥匙与联锁是否齐。
2. Windows 10/11 上插 Cobolt USB，设备管理器应出现 COM；用 Cobolt Monitor 或 `pycobolt.list_lasers()` 读 `sn?`。
3. 向 CNI 邮件索取：MGL-U-532 所配电源的 RS232 协议、上位机安装包、波特率。邮件写清序列号。
4. 若决定接入本仓库：在 `InstrumentManager` 增加激光会话（连接 / 开光 / 功率 / 联锁 / 断开），设备页加一组控件；Cobolt 可先做，CNI 等协议到了再做适配器。

---

## 6. 资料索引

### Cobolt / HÜBNER

- 产品页：<https://hubner-photonics.com/products/lasers/single-frequency-lasers/05-01-series/>
- 手册 2025-04：<https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf>
- 手册 2024-06：<https://hubner-photonics.com/wp-content/uploads/2024/06/D0106-O_Manual-Cobolt-05-01-Series_June_2024.pdf>
- Datasheet：<https://hubner-photonics.com/wp-content/uploads/2014/10/D0350-N_Datasheet-Cobolt-05-01-Series.pdf>
- 软件与驱动：<https://hubner-photonics.com/downloads/>
- 官方 Python：<https://github.com/cobolt-lasers/pycobolt>
- 官方示例：<https://github.com/cobolt-lasers/samples>
- 第三方：<https://pylablib.readthedocs.io/en/stable/devices/Hubner.html>

### CNI / 长春新产业

- MGL-U 手册：<https://cnilaser.com/PDF/MGL-U%20Series%20(500-570nm).pdf>
- 532 nm 高稳定系列总表：<http://www.cnilaser.com/high_stability_laser532.htm>
- 高稳定性产品（含 RS232 表述）：<https://cnilaser.com/C-High-Stability-Laser.htm>
- 支持 / 尺寸：<https://www.cnilaser.com/support.htm>
- PSU-III-LCD（RS-232 工作模式流程，可参考）：<https://www.cnilaser.com/PDF/PSU-III-LCD_manual.pdf>
- 销售：sales@cnilaser.com，+86-431-85603799

### 本仓库相关文件

- 仪器管理：`backend/app/services/instrument_manager.py`
- 仪器 schema：`backend/app/schemas/instruments.py`（尚无激光字段）
- 依赖：`requirements.txt`、`ENV_SETUP.md`
