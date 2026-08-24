# 532 nm 激发激光 Python 可控性调研

**仓库**：NV Measurement Console（`odmr`）  
**日期**：2026-08-24  
**范围**：长春新产业 `MGL-U-532`，以及 Cobolt `0532-05-01-0500-700`  
**目的**：确认官方是否提供 Python 调控、需要什么驱动，以及本仓库后续接入路径。  
**后续实现**：Cobolt 调控已落在同仓库分支，见 `docs/cobolt_laser_control.md`。CNI 仍未实现。

---

## 0. 结论先看

| 项目 | 长春新产业 MGL-U-532 | Cobolt `0532-05-01-0500-700` |
| --- | --- | --- |
| 产品身份 | CNI 全固态 CW 532 nm 绿光（MGL-U 系列） | HÜBNER Photonics **Cobolt Samba™**，05-01 系列，**532 nm / 500 mW**，**USB + CE/CDRH** |
| 官方 Python SDK | **没有**公开 PyPI / GitHub Python SDK | **有**：官方仓库 [`cobolt-lasers/pycobolt`](https://github.com/cobolt-lasers/pycobolt) |
| 官方程序控制方式 | 电源 **RS-232 选配** + 厂商随货「RS-232 设置文件 / 接口说明」；另可选 TTL / 0–5 V 模拟调制 | 控制器 mini-USB 虚拟串口；官方明文协议 + Python / C++ 示例 + LabVIEW + Micro-Manager |
| 要装的驱动 | 激光本身无专用 USB 驱动；电脑端通常只要 **USB–RS232 转接头厂商驱动**（FTDI / CH340 / Prolific） | **Windows 10/11：一般不用装**，系统自动认虚拟 COM；Win 8 及更早才要 Cobolt USB 驱动 |
| 本仓库现状 | `InstrumentManager` 只接锁相（`zhinst`）和微波源（`pyvisa`），**没有激光对象** | 同上 |
| 接入建议 | 先核对电源型号是否带 RS-232，再向 CNI 要协议；没有串口就只能钥匙/旋钮或 TTL/模拟 | 可直接用官方 `pycobolt` 或自写 `pyserial` ASCII 协议 |

对 ODMR / NV 荧光激发来说，两台都是 532 nm CW。**要官方 Python 远程调功率/开关，选 Cobolt 这一台更直接。** CNI 也能电脑控，但取决于电源是否买了 RS-232，而且协议不公开。

---

## 1. 型号识别

### 1.1 长春新产业 MGL-U-532

| 项 | 内容 |
| --- | --- |
| 厂家 | 长春新产业光电技术有限公司（CNI Laser） |
| 系列 | MGL-U（U 型头，风扇 + 热沉，OEM 风格） |
| 波长 | 532 ± 1 nm |
| 工作模式 | CW |
| 典型功率 | 公开参数页约 **1–500 mW / 1000–1500 mW**（可按档选）；高稳定性页也写过 **300–1500 mW** |
| 模式 / 光束 | TEM00，\(M^2 < 1.2\)，出光口束腰约 \(< 1.0\) mm |
| 电源（交流） | **PSU-H-FDA / PSU-H-LED / PSU-SR**（部分页也写 PSU-H-OEM） |
| 调制（选配） | TTL 开关；模拟调制；常见带宽档 DC–1 kHz / 1–10 kHz / 10–30 kHz |
| 电脑控制 | **RS232 control optional**，不是标配 |

公开资料里，电源能力并不相同：

| 电源 | 公开备注 | 对 Python 的含义 |
| --- | --- | --- |
| **PSU-H-FDA** | 不少参数页写 **固定功率**；RS-232 只是部分机型/页脚的选配 | 可能只能钥匙开关 + 可选 TTL/模拟，**不一定能串口调功率** |
| **PSU-H-LED / PSU-SR** | 常见写法：**功率 10–100% 可调；RS232 可选** | 这是电脑调功率的主路径 |
| **PSU-III-LCD**（更老/更小机型电源） | 手册明确有 **RS-232 Working Mode**，并指向单独的「RS-232 System interface operation instructions」 | 说明 CNI 的电脑控走 **电源串口**，不走激光头 USB |

**必须先看本机电源铭牌和订货配置。** 只写 `MGL-U-532` 无法判断有没有 RS-232、能不能调功率。

官方资料：

- [MGL-U series (500–570 nm) 参数页](https://cnilaser.com/PDF/MGL-U%20Series%20(500-570nm).pdf)
- [MGL-U 系列参数页](https://www.cnilaser.com/PDF/MGL-U%20Series.pdf)
- [高稳定性 532 nm 产品页（含 MGL-U-532）](http://cnilaser.com/high_stability_laser532.htm)
- [PSU-III-LCD 操作说明（RS-232 模式）](https://www.cnilaser.com/PDF/PSU-III-LCD_manual.pdf)
- [PSU-H-FDA 操作说明（钥匙/联锁/TTL/模拟，无公开串口命令）](https://www.eforcelaser.com.au/PDF/PSU-H-FDA.pdf)
- [CNI 激光电源页（PSU-A-D / PSU-SR：RS232 可选，可调功率与状态）](https://www.cnilaser.com/Laser-Power-Supply.htm)

### 1.2 Cobolt `0532-05-01-0500-700`

HÜBNER Photonics / Cobolt AB 的型号按固定字段编码：

```text
0532 - 05 - 01 - 0500 - 700
 │      │    │    │      └── 700 = Gen 5b 控制器，USB，CE / CDRH
 │      │    │    └── 0500 = 标称 500 mW
 │      │    └── 01 = 05-01 系列
 │      └── 05 = 05 系列
 └── 0532 = 532 nm
```

配置后缀对照（官方手册 / 2026 数据手册）：

| 后缀 | 控制器 | 通信 | 认证 |
| ---: | --- | --- | --- |
| 500 | Gen 5b | RS-232 | CE / CDRH |
| 600 | Gen 5b | RS-232 | OEM |
| **700** | **Gen 5b** | **USB** | **CE / CDRH** |
| 800 | Gen 5b | USB | OEM |
| 1100 / 1200 | 05-iE 一体机 | USB + RS-232 都有 | CDRH / OEM |

因此 `0532-05-01-0500-700` 就是：

- 商品名：**Cobolt Samba™**
- 系列：**05-01**（外置 Gen 5b 控制器，不是 05-iE 一体机）
- 波长：**532.1 ± 0.3 nm**，单频，线宽公开值 \(< 1\) MHz
- 功率：**500 mW**
- 安全等级：**Class IV / 4**
- 接口：**控制器 mini-USB，出厂配 USB 协议**（不是 500/600 那种原生 RS-232）
- 随箱：激光头、带钥匙控制器、1 m 控制电缆、15 V / 6 A 电源、联锁短路帽

官方资料：

- [05-01 产品页](https://hubner-photonics.com/products/lasers/single-frequency-lasers/05-01-series/)
- [05-01 手册 D0106-R（2025-04）](https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf)
- [05-01 数据手册 D0350-U（2026-01）](https://hubner-photonics.com/wp-content/uploads/2026/01/D0350-U_Datasheet-Cobolt-05-01-Series.pdf)
- [软件 / USB 驱动下载页](https://hubner-photonics.com/downloads/)

---

## 2. 官方有没有 Python 调控？

### 2.1 Cobolt：有官方 Python

手册原文要求用 C++ / Python 时看官方 GitHub：<https://github.com/cobolt-lasers>。

| 资源 | 性质 | 地址 |
| --- | --- | --- |
| **`pycobolt`** | **官方 Python 包**，按 COM 口或序列号连接 | <https://github.com/cobolt-lasers/pycobolt> |
| `samples` | 官方 Python 示例（跨平台） | <https://github.com/cobolt-lasers/samples> |
| Cobolt Monitor™ | 官方 Windows GUI（多激光、USB / RS-232） | [Downloads](https://hubner-photonics.com/downloads/)，当前主流 **6.2.0.0**（2025-06）；老 05-01 Gen 4/5/5b 另有历史包 |
| LabVIEW | 官方驱动包（2012 / 2021） | 同上 Downloads |
| Micro-Manager | 官方适配器仓库 | <https://github.com/cobolt-lasers/Micromanager> |

安装（官方 README，要求 **Python ≥ 3.10**）：

```bash
python -m pip install git+https://github.com/cobolt-lasers/pycobolt.git
```

`pycobolt` 底层是 **`pyserial` 虚拟 COM**，不是 VISA，也不依赖 Cobolt Monitor。Monitor 只是 GUI，Python 可以单独跑。05-01 / Samba 走基类 `CoboltLaser` 的短命令（`@cob1`、`p`、`l0`…）。`Cobolt06*` 子类是 06-01 系列的 SCPI 风格，**不要套到这台 05-01 上**。

官方包已经覆盖本仓库最需要的动作：

| 方法 | 作用 | 底层命令 |
| --- | --- | --- |
| `turn_on()` | 走自动启动 / 预热后出光 | `@cob1` |
| `turn_off()` | 关光 | `l0` |
| `is_on()` | 是否出光 | `l?` |
| `set_power(mW)` / `get_power()` | 设定 / 读取功率（包内用 mW，设备协议用 W） | `p` / `pa?` |
| `constant_power()` / `constant_current()` | 恒功率 / 恒流 | `cp` / `ci` |
| `set_current(mA)` / `get_current()` | 设定 / 读取电流 | `slc` / `i?` |
| `interlock()` | 联锁：0 闭合，1 断开 | `ilk?` |
| `get_fault()` / `clear_fault()` | 故障查询 / 清除 | `f?` / `cf` |
| `get_ophours()` | 工作小时 | `hrs?` |
| `list_lasers()` | 枚举本机 Cobolt | 扫 COM + `sn?` |

最小示例（Windows COM 口以设备管理器为准）：

```python
import pycobolt

laser = pycobolt.CoboltLaser(port="COM5")  # 或 serialnumber="..."
print(laser)                 # 序列号 / 型号 / 波长
print(laser.interlock())     # 必须为 0 才能出光
laser.set_power(200)         # 200 mW；500 mW 机请按实验需要限功率
laser.constant_power()
laser.turn_on()
print(laser.is_on(), laser.get_power())
laser.turn_off()
laser.disconnect()
```

CDRH（本机后缀 700）注意：联锁断开后，手册要求 **`cf` 再 `@cob1` 不够**，还要 **拨钥匙** 才能再启动。

社区备选（**非官方**，协议相同）：[`pylablib.devices.Hubner.Cobolt`](https://pylablib.readthedocs.io/en/stable/devices/Hubner.html)。文档实测对象是 06-01 USB；05-01 短命令多数能用，但优先官方 `pycobolt`。

### 2.2 CNI MGL-U-532：没有公开官方 Python

检索结果（PyPI、GitHub、cnilaser.com、参数页、电源手册）：

1. **没有**名为 `cnilaser` / `cni-laser` 的官方 Python 包。
2. **没有**类似 Cobolt 的公开 GitHub 组织或示例仓库。
3. 电脑控制写在电源上：**RS232 control optional**；LCD 电源手册要求先装厂商 **「RS-232 set up file」**，再看单独的 **「RS-232 System interface operation instructions」**。这两份是随 RS-232 选配件出的，**官网不公开命令表**。
4. `PSU-H-FDA` 公开操作说明只有：钥匙、急停、联锁、TTL/模拟 BNC。**没有** Python、SCPI 或十六进制命令。
5. `pylablib` 设备列表有 Cobolt / Toptica / NKT 等，**没有 CNI**。

所以：CNI **可以**电脑控，但官方给的是 **Windows 串口配置程序 + 纸质/PDF 协议**，不是开源 Python SDK。要 Python，只能：

1. 向 `sales@cnilaser.com` 提供 **电源型号 + 序列号**，索取 RS-232 协议和设置文件；
2. 用 `pyserial` 按协议自写薄封装；
3. 或者不走串口，用采集卡 / 锁相 Aux 出 TTL 或 0–5 V 模拟调光。

未拿到本机协议之前，**不要猜十六进制帧**。网上 `0xAA ...` 一类例子多半是测距模块或别的工业激光，不是 CNI MGL 电源。

---

## 3. 驱动与操作系统

### 3.1 Cobolt `…-700`（USB）

通信在 **外置控制器的 mini-USB**，不是激光头。系统把它认成 **串口（虚拟 COM）**。

| 系统 | 驱动 |
| --- | --- |
| **Windows 10 / 11** | **一般不用装。** 插上即出现 COM。手册与 [Downloads](https://hubner-photonics.com/downloads/) 写明 Win10/11 自动识别。 |
| Windows 8 / 7 / XP | 装 **Cobolt USB Laser Device Driver**（同 Downloads 页）。Win7/XP、Win8 各有安装 PDF。 |
| Linux | 内核 USB-serial 通常直接出 `/dev/ttyUSB*` 或 `/dev/ttyACM*`；用户需加入 `dialout`。 |
| 用 USB–RS232 转接头去接 **RS-232 配置机**（后缀 500/600） | **不要装 Cobolt USB 驱动**，只装转接头厂家驱动。本机是 **700，用不到这条**。 |

串口参数（手册 6.2，Python / 终端都要一致）：

| 参数 | 值 |
| --- | --- |
| 波特率 | **115200** |
| 数据位 / 校验 / 停止位 | 8 / 无 / 1 |
| 命令结束符 | **CR**（`\r`） |
| 应答结束符 | **CR + LF** |
| 主动上报 | 无；只应答 |
| 非法命令 | `Syntax error: illegal command` |
| 成功写命令 | `OK` |

GUI 另需 **.NET 4.7.2**（Win10+ 一般已有）。Python 路径不需要 .NET。

官方 05-01 命令（手册 6.3，与 `pycobolt` 基类一致）：

| 命令 | 含义 |
| --- | --- |
| `l?` | 开关状态，0/1 |
| `@cob1` | 开激光（固定预热电流，约 60 s） |
| `l0` | 关激光 |
| `p` / `p?` | 设 / 读功率设定值（W） |
| `pa?` | 内测功率（W） |
| `i?` / `glc?` / `slc` | 实际电流 / 电流设定 / 设电流（A） |
| `cp` / `ci` | 恒功率 / 恒流 |
| `ilk?` | 联锁 |
| `leds?` | 4 个 LED 位图 |
| `f?` / `cf` | 故障 / 清故障 |
| `sn?` / `hrs?` | 序列号 / 小时数 |

### 3.2 CNI MGL-U-532

激光头到电源是厂家多芯电缆，**电脑只连电源**。

| 路径 | 需要的驱动 / 硬件 |
| --- | --- |
| 电源 DB9 RS-232 → 电脑原生 COM | 一般 **不用驱动**；确认是直连还是交叉（null-modem） |
| 电源 DB9 → **USB–RS232** | **转接头驱动**（常见 FTDI、CH340、Prolific）。不是 CNI 激光驱动。 |
| 厂商「RS-232 set up file」 | Windows 上位机 / 端口初始化，随选配件提供，**不是 Python 包** |
| TTL BNC | 无需串口驱动；要能出 TTL 的 DAQ / 锁相 Aux / 函数发生器 |
| 模拟 0–5 V BNC | 同上；模拟调光时手册要求电源处于 **恒流** |

公开手册 **没有** 写死 MGL-U + PSU-H 的波特率。行业常见 9600 或 115200，**以 CNI 协议页为准**。LCD 电源还要求：先在面板选 RS-232 工作模式；有的版本写通信时激光要按说明处于可通讯状态。

CNI 电源页对带 RS-232 的 PSU-A-D / PSU-SR 的表述是：连电脑后可 **控制功率并监视状态**。MGL-U 能否做到这一步，完全取决于订货时有没有买这个选件。

---

## 4. 和本仓库的关系

当前仪器栈（`backend/app/services/instrument_manager.py`、`requirements.txt`）：

```text
前端 /device
    → 锁相  zhinst.toolkit.Session
    → 微波  pyvisa（Keysight 一类 SCPI）
    → 激光  （无）
```

ODMR / 电流跟踪 / EKF 都假设 **532 nm 激发已经开着且功率稳定**，软件只扫微波、读锁相。把激光写进控制台是新能力，不是现有闭环的一部分。

若以后要接：

| 激光 | 建议依赖 | 接入方式 |
| --- | --- | --- |
| Cobolt 05-01 | `pycobolt`（自带 `pyserial`） | 新 `LaserConnectRequest` + 开关/功率/联锁/故障；**不要**走 `pyvisa` |
| CNI MGL-U | `pyserial` + 厂商协议（拿到后再写） | 同样串口对象；命令集与 Cobolt 不同，应分驱动类 |

本仓库 Python 目标是 3.11–3.13，满足 `pycobolt` 的 ≥3.10。

---

## 5. 选型与落地清单

### 5.1 只要官方 Python：选 Cobolt

`0532-05-01-0500-700` 已经具备：

- 官方 Python 包与示例；
- Win10/11 免驱虚拟 COM；
- 公开 ASCII 协议，也能不用 `pycobolt`、直接 `pyserial`；
- 官方 GUI 便于第一次对光、看联锁和 LOCK LED。

实验台建议顺序：

1. 头装在热阻 \(< 0.2\) K/W 的热沉上（可用 Cobolt HS-04）。
2. 联锁短接，钥匙 OFF，上电，等 POW 稳。
3. USB 进控制器，设备管理器看 COM。
4. 先开 Cobolt Monitor 确认能搜到、能 LOCK。
5. 关掉 Monitor（避免占 COM），再跑 `pycobolt`。
6. CDRH：联锁或故障后先 `cf`，再拨钥匙，再 `@cob1`。

### 5.2 CNI：先确认电源，再要协议

向供应商 / `sales@cnilaser.com` 确认：

1. 电源准确型号：`PSU-H-FDA` / `PSU-H-LED` / `PSU-SR` / 其他；
2. 订货是否含 **RS-232**；
3. 是固定功率还是 10–100% 可调；
4. 索取 **RS-232 设置文件** 和 **接口操作说明（命令表、波特率、帧格式）**；
5. 是否有 TTL / 模拟，模拟是否要求恒流。

若只有 PSU-H-FDA 且无 RS-232：Python **不能**调这台头，只能钥匙 + 可选 BNC。

### 5.3 安全（两台都适用）

- Samba 500 mW 为 **Class 4**；MGL-U 按订货功率也可能到瓦级。
- 必须护目镜、快门、联锁；软件默认应 **关光、限功率**。
- 本仓库若以后加激光 API，应有联锁检查、功率上限和断开时关光。

---

## 6. 推荐下一步（实现不在本次范围）

1. **现场核对**：CNI 电源铭牌；Cobolt 控制器 USB 口标签是否写 USB（与 700 一致）。
2. **Cobolt 联调**：Monitor → `pycobolt` 开/关/设功率/读 `ilk?`。
3. **CNI**：拿到协议后再写 `pyserial` 封装；没有协议不要在仓库里猜命令。
4. **产品化**：在 `InstrumentManager` 增加独立激光会话，与锁相、微波并列，默认模拟/离线。

---

## 7. 资料索引

| 文档 | 用途 |
| --- | --- |
| <https://github.com/cobolt-lasers/pycobolt> | 官方 Python |
| <https://github.com/cobolt-lasers> | 官方示例 / Micro-Manager |
| <https://hubner-photonics.com/downloads/> | Monitor、USB 驱动、LabVIEW |
| <https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf> | 型号编码、串口参数、命令表 |
| <https://hubner-photonics.com/wp-content/uploads/2026/01/D0350-U_Datasheet-Cobolt-05-01-Series.pdf> | 500/600/700/800 配置定义、Samba 规格 |
| <https://pylablib.readthedocs.io/en/stable/devices/Hubner.html> | 社区 Python（非官方） |
| <https://cnilaser.com/PDF/MGL-U%20Series%20(500-570nm).pdf> | MGL-U 规格与电源脚注 |
| <https://www.cnilaser.com/PDF/PSU-III-LCD_manual.pdf> | CNI 电源 RS-232 工作模式（需另附协议） |
| <https://www.cnilaser.com/Laser-Power-Supply.htm> | CNI 电源 RS-232 选配说明 |
| `sales@cnilaser.com` / +86-431-85603799 | 索取本机 RS-232 协议与设置文件 |
