# 532 nm 激光器 Python 调控调研：CNI MGL-U-532 与 Cobolt 0532-05-01-0500-700

**仓库**：`odmr`（NV Measurement Console）  
**日期**：2026-08-24  
**范围**：官方是否提供 Python 可控接口、需要什么驱动/软件、如何接到本仓库。  
**结论先行**：Cobolt 这一台**有官方 Python SDK**；CNI MGL-U-532 **没有公开官方 Python 包**，能否用 Python 调取决于配套电源是否选了 RS-232，以及能否向长春新产业要到《RS-232 System interface operation instructions》。

当前后端只接了 Zurich 锁相（`zhinst-toolkit`）和微波源（PyVISA）。仓库里还没有激光器抽象。本文只做调研整理，不改运行时代码。

---

## 1. 一句话对照

| 项目 | CNI MGL-U-532 | Cobolt 0532-05-01-0500-700 |
| --- | --- | --- |
| 厂家 | 长春新产业光电（CNI Laser） | Cobolt AB / HÜBNER Photonics |
| 产品线 | MGL-U 系列（500–570 nm） | Cobolt 05-01 Series，商品名 **Samba™** |
| 波长 / 模式 | 532 ± 1 nm，CW，TEM00 | 532.1 ± 0.3 nm，单频 CW，TEM00 |
| 标称功率 | 规格页常见 1–500 mW 或 1000–1500 mW | **500 mW**（型号第 4 段 `0500`） |
| 电脑接口 | 电源上的 **DB9 RS-232（可选）**；另有 TTL / 0–5 V 模拟调制（可选） | 控制器 **mini-USB（USB 虚拟串口）**，本型号为 USB 配置 |
| **官方 Python SDK** | **无公开包** | **有：`pycobolt`** |
| 官方示例 | 无公开 Python 示例 | [cobolt-lasers/samples](https://github.com/cobolt-lasers/samples)（Python + C++） |
| 官方 GUI | 随货「RS-232 set up file」（Windows），不公开下载 | **Cobolt Monitor™** |
| 第三方 Python | 未见成熟驱动 | `pylablib.devices.Hubner.Cobolt` |
| 本仓库接入难度 | 中高：先确认电源型号和协议 | 低：官方包 + 公开指令集 |

---

## 2. Cobolt 0532-05-01-0500-700

### 2.1 型号解码

官方手册把 05-01 型号写成：

```text
XXXX – 05 – 01 – XXXX – XXX
波长    系列   功率    配置
```

本机 `0532-05-01-0500-700` 对应：

| 字段 | 值 | 含义 |
| --- | --- | --- |
| `0532` | 532 nm | Cobolt Samba™ |
| `05-01` | 05-01 Series | 外置控制器 + 激光头（不是 05-iE 一体机） |
| `0500` | 500 mW | 标称输出 |
| `700` | USB + CE / CDRH | Gen 5b 控制器，**USB 通信**，带钥匙开关和联锁 |

配置码对照（手册 / 规格书）：

| 尾码 | 通信 | 认证 |
| --- | --- | --- |
| 500 | RS-232 | CE / CDRH |
| 600 | RS-232 | OEM（无钥匙开关） |
| **700** | **USB** | **CE / CDRH（本机）** |
| 800 | USB | OEM |

因此这台机是 **Samba 532 nm / 500 mW / USB / CDRH**。电脑端看到的是 **USB 虚拟 COM 口**，不是原生 DB9。手册要求从控制器上的 **mini-USB** 口连电脑。

产品页：<https://hubner-photonics.com/products/lasers/single-frequency-lasers/05-01-series/>  
手册（2025-04）：<https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf>  
规格书：<https://hubner-photonics.com/wp-content/uploads/2026/01/D0350-U_Datasheet-Cobolt-05-01-Series.pdf>

### 2.2 官方 Python：有

HÜBNER / Cobolt 在手册第 6 章明确写：C++ / Python 示例见官方 GitHub <https://github.com/cobolt-lasers>。

#### A. `pycobolt`（官方 SDK）

| 项 | 内容 |
| --- | --- |
| 仓库 | <https://github.com/cobolt-lasers/pycobolt> |
| 自称 | “Official python package for Cobolt Lasers” |
| 版本 | `setup.cfg` 当前为 **0.2.2** |
| 语言 | Python **≥ 3.10** |
| 依赖 | `pyserial >= 3.5` |
| 安装 | `pip install git+https://github.com/cobolt-lasers/pycobolt.git`（**未上 PyPI**） |
| 许可 | MIT |

连接方式：COM 口或序列号。05-01 走基类 `CoboltLaser`（`-06-` / `-08-` 才分子类）。

```python
import pycobolt

laser = pycobolt.CoboltLaser(port="COM5")  # Linux 常见为 /dev/ttyUSB0 或 /dev/ttyACM0
laser.turn_on()                 # @cob1，走自动温控 + 约 60 s 预热
laser.constant_power(power=100) # 恒功率，单位 mW（内部转成 W 再发 p）
print(laser.get_power())        # pa?，内部光电二极管读数，mW
print(laser.interlock())        # ilk?，0=闭合，1=断开
laser.turn_off()                # l0
laser.disconnect()
```

基类已封装的常用方法：`turn_on` / `turn_off` / `is_on` / `interlock` / `get_fault` / `clear_fault` / `constant_current` / `set_current` / `get_current` / `constant_power` / `set_power` / `get_power` / `get_ophours` / `send_cmd`。也可用 `pycobolt.list_lasers()` 枚举本机已连接的 Cobolt。

注意：`with CoboltLaser(...) as laser:` 退出时会 **关光并断开**。CDRH 机型打开联锁后，手册要求只能用 **钥匙开关** 重新出光，软件 `@cob1` 不够。

#### B. `cobolt-lasers/samples`（官方最小示例）

<https://github.com/cobolt-lasers/samples>

`hello_laser`：枚举 COM 口、选 Cobolt、读序列号。Python 侧只需 `pyserial`。适合先确认口、再决定是否上 `pycobolt`。

#### C. 官方其它集成（非 Python，但说明厂家支持二次开发）

| 产物 | 用途 | 来源 |
| --- | --- | --- |
| Cobolt Monitor™ 6.2.x | Windows GUI，USB / RS-232 自动发现 | <https://hubner-photonics.com/downloads/> |
| LabVIEW 2012 / 2021 驱动包 | LabVIEW 仪器集成 | 同一下载页 |
| Micro-Manager adapter | 显微镜软件 | <https://github.com/cobolt-lasers/Micromanager> |

GUI 需要 **.NET 4.7.2**。不要和 Python 同时占同一个 COM 口。

### 2.3 驱动：需要什么

通信本质是 **USB CDC / 虚拟串口**。操作系统认出 COM 口之后，Python 只走 `pyserial`，**不再需要 Cobolt 专用 Python 驱动 DLL**。

| 系统 | 驱动 |
| --- | --- |
| **Windows 10 / 11** | 插上即可，系统装 USB 串口驱动，设备管理器出现 COM。手册写明一般 **不必再装厂家驱动**。 |
| Windows 8 及更早 | 必须装 Cobolt 签名 USB 驱动：<https://hubner-photonics.com/downloads/> |
| Linux | 内核 `cdc_acm` / `usbserial`，节点 `/dev/ttyACM*` 或 `/dev/ttyUSB*`。用户需加入 `dialout`（或等价）组。 |
| macOS | 通常也是 USB 串口；以系统识别到的 `/dev/cu.*` 为准。 |

USB 识别信息（同系列文档）：Vendor ID **`0x25DC`**（Cobolt）。产品 ID 以实物 `lsusb` / 设备管理器为准。

**不要装错驱动**：本机尾码是 `700`（USB）。若误当成 RS-232 机去装 USB–RS232 转接头驱动，或反过来给 USB 机只装转接头驱动，都会连不上。RS-232 配置的控制器才需要转接头厂家驱动，且 **不要** 再装 Cobolt USB 驱动。

### 2.4 公开串口协议（05-01 手册 §6）

| 参数 | 值 |
| --- | --- |
| 波特率 | **115200** |
| 数据位 / 校验 / 停止位 | 8 / 无 / 1 |
| 命令结束 | **CR**（`\r`） |
| 应答结束 | **CR + LF** |
| 大小写 | 区分大小写 |
| 参数分隔 | 单个空格 |
| 成功应答 | 数值、字符串或 `OK` |
| 非法命令 | `Syntax error: illegal command` |

常用指令（手册表；功率单位为 **W**）：

| 命令 | 作用 |
| --- | --- |
| `l?` | 出光状态，0=关，1=开 |
| `@cob1` | 开激光（固定预热电流约 60 s） |
| `l0` | 关激光 |
| `p <W>` / `p?` | 设置 / 读取功率设定 |
| `pa?` | 内部实测功率 |
| `i?` / `glc?` / `slc <A>` | 实际电流 / 电流设定 / 设电流 |
| `cp` / `ci` | 恒功率 / 恒电流 |
| `ilk?` | 联锁，0=闭合 |
| `leds?` | 4 个 LED 位图 |
| `f?` / `cf` | 故障码 / 清故障 |
| `sn?` / `hrs?` | 序列号 / 运行小时 |

手册建议 05-01 用 **恒功率**；规格只保证在标称功率 100% 预热完成后。Samba 500 mW 为 **Class 4**。

联锁重新闭合后：先 `cf` 再 `@cob1`。CDRH（本机）重启出光仍要以钥匙为准。

### 2.5 第三方 Python（可选）

[pylablib Hubner Cobolt](https://pylablib.readthedocs.io/en/stable/devices/Hubner.html) 封装同一套串口协议，在 06-01 USB 上测过，05-01 指令兼容：

```python
from pylablib.devices import Hubner
laser = Hubner.Cobolt("COM5")
laser.set_output_power(0.10)  # W
laser.close()
```

本仓库若要少依赖，优先官方 `pycobolt` + `pyserial`。

---

## 3. CNI MGL-U-532（长春新产业）

### 3.1 产品是什么

MGL-U-532 是 CNI 的 **LD 泵浦全固态 532 nm 连续绿光**，U 系列机头（约 142.5 × 60 × 50 mm）。规格页：

| 项 | 公开规格 |
| --- | --- |
| 波长 | 532 ± 1 nm |
| 模式 | CW，TEM00，M² < 1.2 |
| 功率 | 1–500 mW 或 1000–1500 mW（订货时选定） |
| 稳定性 | rms 4 h：<2% / <1%（可选 <0.5%） |
| 电源 | **PSU-H-FDA / PSU-H-LED / PSU-SR**（以及 OEM 的 PSU-SR-OEM） |
| 调制 | 可选 TTL / 模拟，频段 DC–1 kHz / 1–10 kHz / 10–30 kHz |
| 电脑控制 | **RS-232 为选件**，且只写在可调功率电源上 |

规格书：<https://cnilaser.com/PDF/MGL-U%20Series%20(500-570nm).pdf>  
中文产品页：<http://www.cnilaser.com/C-high_stability_laser532.htm>

脚注（关键）：

- **PSU-H-FDA**：固定输出功率，面板/钥匙开关，**不是**软件调功率的型号。
- **PSU-H-LED / PSU-SR**：功率可调 10–100%，**RS-232 可选**。

没有电源型号和选件清单，就不能判断这台 MGL-U-532 能不能被 Python 调功率。

### 3.2 官方 Python：没有公开 SDK

在 CNI 官网、规格书、电源说明书和公开代码库里 **没有** 找到：

- 名为 CNI / MGL 的官方 Python 包（PyPI / GitHub）
- 公开的完整 RS-232 指令表
- 类似 `pycobolt` 的官方 SDK

公开文档只指向两样随货材料：

1. **「RS-232 set up file」**（Windows 安装包 / 上位机）
2. **「RS-232 System interface operation instructions」**（通信说明，官网未挂 PDF）

PSU-III-LCD 说明书（同厂电源，流程可参考）：<https://www.cnilaser.com/PDF/PSU-III-LCD_manual.pdf>

要点：

- 电源背面有 **RS-232**（标准串口线连电脑）。
- 须先装厂家「RS-232 set up file」。
- 面板进入 **RS-232 工作模式** 后才能被上位机控。
- 文档写「only when the laser is off, users can communicate」——联机时机以随货说明书为准，不要按 Cobolt 的热插拔习惯套。
- 退出 RS-232 菜单即断开软件控制。

PSU-H-OEM 说明书只有 TTL / 模拟，**没有** RS-232 章节：<https://www.eforcelaser.com.au/PDF/PSU-H-OEM.pdf>  
PSU-A-D / PSU-SR 产品页写「Integrated RS232 option provides communication protocol」，协议仍不公开：<https://www.cnilaser.com/Laser-Power-Supply.htm>

**结论**：CNI 提供的是 **Windows 上位机 + 非公开串口协议**，不是官方 Python 库。Python 只能自己用 `pyserial` 按协议发字节。协议要向销售/售后索取（`sales@cnilaser.com`，+86-431-85603799）。

### 3.3 驱动：需要什么

CNI 这一路 **不是 USB 仪器协议**，而是电源上的 **RS-232**。

| 场景 | 需要的驱动 / 软件 |
| --- | --- |
| 电源 DB9 直连电脑串口 | 操作系统自带 COM，**无厂家 USB 驱动** |
| USB–RS232 转接头 | **转接头芯片驱动**（FTDI / CH340 / CP210x / Prolific 等），不是 CNI 驱动 |
| 厂家上位机 | 随货「RS-232 set up file」；网上无稳定公开下载 |
| Python | `pyserial`；**没有** CNI 专用 `.sys` / `.dll` 仪器驱动 |
| 只用 TTL / 模拟 | 不需要串口驱动；需要能出 TTL 或 0–5 V 的卡（本仓库已有 Zurich 锁相 Aux） |

波特率、校验、帧格式 **未在公开 PDF 中给出**。网上 9600 8N1 的说法多半是套用别的激光器，**不能当 CNI 协议**。以随货《RS-232 System interface operation instructions》为准。

### 3.4 不靠 RS-232 时，Python 仍可能控开关/功率

若订了调制选件，电源背面 BNC：

**TTL（Remote）**

- 无信号 / 开路：连续出光
- 低电平：最小或关
- 高电平：最大功率

**模拟 0–5 V（Remote，且须恒流）**

- 无信号：关
- 0–5 V：功率随电压
- 5 V：最大

本仓库已有 Zurich 锁相。若 Aux 能稳定输出 0–5 V 或 TTL，可以 **不经过 CNI 串口**，用现有 `zhinst-toolkit` 做开关或粗调功率。这不是厂家 Python SDK，但是实验室里常见、也更确定的路。切换 Local / Remote 前钥匙必须在 OFF。

### 3.5 现场需要先看清的三件事

1. **电源丝印**：`PSU-H-FDA`（固定功率，基本无软件调光）还是 `PSU-H-LED` / `PSU-SR`（可调，可能有 RS-232）。
2. **背面有没有 DB9**，以及订货单是否含 RS-232。
3. **出厂资料**里有没有「RS-232 set up file」和通信说明。没有就向 CNI 要，并索要 **波特率和指令表**（开/关、设电流、设功率、读状态）。

没有这三项，不能在本仓库里写可靠的 CNI 驱动。

---

## 4. 和本仓库的关系

现有仪器栈：

| 设备 | 后端 | 发现方式 |
| --- | --- | --- |
| Zurich 锁相 | `zhinst-toolkit` | LabOne |
| 微波源 | PyVISA | VISA 资源串 |
| 激光器 | **无** | — |

ODMR / 电流跟踪现在默认激光一直开着。要把 532 nm 泵浦纳入设备页，建议：

1. **先接 Cobolt**：官方 SDK、公开指令、USB 虚拟串口，和现有「扫资源 → 连接 → 存参数」一致。
2. **CNI 先做硬件确认**，再决定：
   - 有 RS-232 + 协议：薄封装 `pyserial`（不要猜指令）；
   - 只有 TTL/模拟：用锁相 Aux，不写假串口驱动；
   - 只有 PSU-H-FDA：软件只能读「人工已开光」，不能调功率。
3. 两台激光器不要同时假设同一套 SCPI。Cobolt 是短 ASCII；CNI 协议未公开，不能复用 Cobolt 的 `@cob1` / `p`。

安全：Samba 500 mW 为 4 类；MGL-U-532 视功率也可能是 3B/4。软件默认应 **上电不自动开光**，联锁未闭合禁止 `turn_on`。

---

## 5. 推荐软件栈（若下一步写驱动）

### Cobolt（可直接做）

```text
pycobolt  (官方, git+https://github.com/cobolt-lasers/pycobolt.git)
    └── pyserial >= 3.5
Windows 10/11: 系统 USB 串口驱动
Linux: cdc_acm/usbserial + dialout
可选 GUI: Cobolt Monitor 6.2.x（调试时用，运行时不要占口）
```

最小自检（有硬件时）：

```python
import pycobolt
for laser in pycobolt.list_lasers():
    print(laser)
    print("sn", laser.send_cmd("sn?"))
    print("on", laser.is_on(), "ilk", laser.interlock())
```

### CNI（缺协议，不能先写死指令）

```text
pyserial
    └── 操作系统 COM / USB-RS232 芯片驱动
+ CNI 随货协议 PDF（待索取）
+ 可选：厂家 Windows 上位机（只用于对照口令和波特率）
+ 可选：Zurich Aux → TTL/模拟（无协议时的退路）
```

向 CNI 索取时建议写明：型号 `MGL-U-532`、电源型号、是否 RS-232、要 **波特率、数据位、结束符、开/关/设功率/设电流/读状态** 的完整帧。

---

## 6. 来源

### Cobolt / HÜBNER

- 05-01 手册 D0106-R（2025-04），§3 型号、§6 串口与指令、§6.4 Monitor：  
  <https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf>
- 05-01 产品页（Samba 0.5 W，Monitor / USB Driver / LabVIEW）：  
  <https://hubner-photonics.com/products/lasers/single-frequency-lasers/05-01-series/>
- 规格书 D0350-U（配置码 500/600/700/800）：  
  <https://hubner-photonics.com/wp-content/uploads/2026/01/D0350-U_Datasheet-Cobolt-05-01-Series.pdf>
- 软件与 USB 驱动：<https://hubner-photonics.com/downloads/>
- 官方 Python：<https://github.com/cobolt-lasers/pycobolt>（v0.2.2，`pyserial`）
- 官方示例：<https://github.com/cobolt-lasers/samples>
- 第三方：<https://pylablib.readthedocs.io/en/stable/devices/Hubner.html>

### CNI

- MGL-U 规格（电源脚注：FDA 固定功率；LED/SR 可调 + RS-232 可选）：  
  <https://cnilaser.com/PDF/MGL-U%20Series%20(500-570nm).pdf>
- MGL-U 总表：<https://www.cnilaser.com/PDF/MGL-U%20Series.pdf>
- 532 nm 产品页：<http://www.cnilaser.com/C-high_stability_laser532.htm>
- PSU-III-LCD（RS-232 模式与「set up file」）：  
  <https://www.cnilaser.com/PDF/PSU-III-LCD_manual.pdf>
- 电源页（RS-232 选件表述）：<https://www.cnilaser.com/Laser-Power-Supply.htm>
- PSU-H-OEM（仅 TTL/模拟）：<https://www.eforcelaser.com.au/PDF/PSU-H-OEM.pdf>

检索截止 2026-08-24。未在 PyPI / GitHub / CNI 官网找到官方 `cni` / `mgl` Python 包。

---

## 7. 待现场确认

- [ ] Cobolt：Windows 设备管理器 / `lsusb` 是否出现 VID `25DC` 和 COM 口
- [ ] Cobolt：钥匙、联锁短路片、散热是否满足手册（基板热阻 < 0.15 K/W）
- [ ] CNI：电源准确型号（FDA / LED / SR）
- [ ] CNI：是否有 DB9，订货是否含 RS-232
- [ ] CNI：是否有上位机安装包和通信说明书
- [ ] CNI：是否订了 TTL 或模拟调制（决定能否走锁相 Aux）
- [ ] 两台是否会同时接入；若是，设备页需要两个独立连接槽

确认 Cobolt 口通、并拿到 CNI 协议或调制配置后，再在 `instrument_manager` 里加激光器后端。
