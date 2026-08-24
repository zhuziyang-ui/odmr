# 532 nm 激光器 Python 远程控制调研

**仓库**：NV Measurement Console（当前只接 Zurich 锁相 + PyVISA 微波源，设备页没有激光器）  
**日期**：2026-08-24  
**范围**：长春新产业 `MGL-U-532`，以及 Cobolt / HÜBNER Photonics `0532-05-01-0500-700`  
**问题**：有没有官方 Python 可调控？需要什么驱动？  
**结论先看**：Cobolt 有官方 Python SDK 和公开串口协议，Windows 10/11 接 USB 通常免装驱动；CNI 没有公开的官方 Python 包，计算机控制依赖电源选配的 RS-232 + 随货 Windows 软件/协议手册，或 TTL/模拟调制。

---

## 0. 一页对照

| 项 | 长春新产业 MGL-U-532 | Cobolt `0532-05-01-0500-700` |
| --- | --- | --- |
| 厂商 | 长春新产业光电技术有限公司（CNI） | Cobolt AB / HÜBNER Photonics（瑞典） |
| 商品名 | MGL-U 系列 532 nm CW DPSS | Cobolt Samba™，05-01 系列 |
| 波长 / 模式 | 532±1 nm，CW，TEM00，M² < 1.2 | 532 nm 单频 CW DPSS，线宽 < 1 MHz |
| 功率档 | 规格书分 1–1000 mW 与 1000–1500 mW | 本型号 = **500 mW**（`0500`） |
| 安全等级 | 按功率通常 IIIB/IV，以铭牌为准 | Samba 500 mW 为 **Class IV / 4** |
| 官方 Python 包 | **未发现** | **有**：[`pycobolt`](https://github.com/cobolt-lasers/pycobolt)（官方，Python ≥ 3.10） |
| 官方示例代码 | 无公开仓库 | [`cobolt-lasers/samples`](https://github.com/cobolt-lasers/samples)（Python + C++） |
| 公开命令集 | **未公开**；随 RS-232 选件给《RS-232 System interface operation instructions》 | **公开**：05-01 手册 §6.3 |
| 官方 GUI | Windows「RS-232 set up file」上位机（随货，非公开 GitHub） | Cobolt Monitor™（Windows 10/11，需 .NET 4.7.2） |
| 其它官方集成 | 未见 | LabVIEW、Micro-Manager 适配器 |
| 第三方 Python | 需自写 `pyserial` | [`pylablib.devices.Hubner.Cobolt`](https://pylablib.readthedocs.io/en/latest/devices/Hubner.html) |
| 物理接口 | 电源箱后板 **DB9 RS-232（选配）**；BNC TTL / 0–5 V 模拟（选配） | 控制器 **mini-USB**（本型号后缀 `700` = USB + CE/CDRH） |
| OS 驱动 | 原生 RS-232：系统串口即可；无串口时用 USB–RS232 转接头驱动（FTDI/CH340/Prolific） | **Win10/11：系统自动识别成 COM，一般不用装 Cobolt 驱动**；Win8 及更早要装官方 USB 驱动 |
| Python 依赖 | `pyserial`（拿到协议后） | `pyserial>=3.5`（`pycobolt` 已声明） |
| 本仓库现状 | 未接入；`requirements.txt` 无 `pyserial` | 未接入；可直接按官方包接入 |

**对本仓库的含义**：当前 `/device` 只扫锁相和微波。若要把绿光泵浦纳入 Python/后端控制，**Cobolt 这条路已经具备官方 SDK**；**CNI 必须先确认电源型号是否带 RS-232，并向销售索取该电源的协议**，不能按公开文档直接写驱动。

---

## 1. 长春新产业 MGL-U-532

### 1.1 产品是什么

[MGL-U 系列规格书](https://www.cnilaser.com/PDF/MGL-U%20Series.pdf) 把 `MGL-U-532` 列为 532±1 nm CW 全固态绿光激光器：TEM00，M² < 1.2，光斑 < 1.0 mm，发散角 < 1.5 mrad，偏振比 > 100:1，预热 < 5 min，底座高度 27.4 mm，激光头典型功耗 15 W（40 °C 时 < 25 W），底座最高 50 °C，工作环境 10–35 °C，寿命 > 10000 h。头尺寸约 142.5 × 60 × 50 mm、1.0 kg，需装在散热良好的热沉上，可选 `TC-04-FS`。

同系列中文产品页也列出 OEM / 风扇散热版本：`MGL-U-532` OEM 约 300–1500 mW，[光纤输出 `MGL-U-532-SM`](http://www.cnilaser.com/C-high_stability_laser532.htm) 约 1–400 mW。用户写的是 `MGL-U-532`，接入前要对照铭牌确认是自由空间头还是光纤头、额定功率是多少。

### 1.2 电源决定能不能用电脑调

控制面不在激光头，而在配套电源。官方规格书写明 AC 电源为 `PSU-H-LED` / `PSU-H-FDA` / `PSU-SR`：

| 电源 | 功率调节 | 计算机控制 |
| --- | --- | --- |
| `PSU-H-FDA` | **固定出厂功率** | 规格书未把 RS-232 标为可调功率途径 |
| `PSU-H-LED` | 面板可调约 **10–100%** | **RS-232 为选件** |
| `PSU-SR` / `PSU-SR-OEM` | 可调约 10–100% | **RS-232 为选件** |

[500–570 nm 分册](https://cnilaser.com/PDF/MGL-U%20Series%20(500-570nm).pdf) 脚注写得很清楚：FDA 电源固定功率；LED / SR / SR-OEM「Output power adjustable 10-100%; RS232 control optional」。

同族电源页 [Laser Power Supply](https://www.cnilaser.com/Laser-Power-Supply.htm) 对 `PSU-SR` 的 RS-232 选件描述是：「Connect computer to control laser power and monitor laser working state」，并写「Integrated RS232 option provides communication protocol」。协议存在，但是**选件随货提供，不是公开 PyPI/GitHub SDK**。

### 1.3 官方有没有 Python 包

公开检索结果：

- CNI 官网（`cnilaser.com`）产品页、规格 PDF、电源说明书里**没有** Python SDK、pip 包或 GitHub 仓库。
- 未发现 `cnilaser` / `cni-laser` 一类官方 Python 项目。
- 电源说明书把计算机控制指向 Windows 上位机安装包，而不是脚本库。

因此：**没有可直接 `pip install` 的官方 Python 调控库。**  
官方提供的是：

1. 电源前面板（电流/功率模式、旋钮）。
2. 选配 RS-232 + Windows「RS-232 set up file」+《RS-232 System interface operation instructions》。
3. 选配 TTL 开关调制、0–5 V 模拟调功率（BNC）。

同类电源 [PSU-III-LCD 操作说明](https://www.cnilaser.com/PDF/PSU-III-LCD_manual.pdf) 是目前能公开读到的最完整计算机控制说明（H 系列面板交互同类）。要点：

- 后板有 **RS-232 接头**，需 RS-232 通信线接到电脑。
- 使用前要安装「RS-232 set up file」。
- 菜单切到 **RS-232 工作模式** 后，才能由软件控制；按 MENU 会断开。
- 说明书写「Only when the laser is off, users can communicate with the upper computer」，具体时序以随货协议为准。
- **该 PDF 不列出波特率、校验、指令助记符。** 这些在单独的 RS-232 界面说明书里。

公开网页上常见的「9600 8N1 + 自拟 ASCII」**不能当作 CNI 官方协议**，那是其它厂商或通用串口习惯。未拿到随货手册前，不要在本仓库写死命令。

### 1.4 需要什么驱动

按实际接线分三类：

| 接线 | 驱动 | Python 侧 |
| --- | --- | --- |
| 电源 DB9 ↔ 电脑原生 COM | Windows 自带串口，**不必装厂商 USB 驱动** | 装 `pyserial`，按随货协议发命令 |
| 电源 DB9 ↔ USB–RS232 转接头 | **转接头芯片驱动**（常见 FTDI / CH340 / Prolific），不是 CNI 激光驱动 | 设备管理器里出现 `COMx` 后再用 `pyserial` |
| 只用 BNC TTL / 0–5 V 模拟 | 不需要串口驱动；需要信号源或采集卡 | 走现有 DAQ / 锁相 Aux，不经过 CNI 软件 |

官方 Windows 上位机还要装随货的「RS-232 set up file」。那是 GUI 安装包，**不是** Python 扩展模块，也不能替代协议文档。

### 1.5 拿到协议后，Python 能调什么

在电源确有 RS-232、并处于 RS-232 模式时，官方表述是「control laser power and monitor laser working state」。结合面板功能，计算机侧通常至少要覆盖：

- 开/关或进入远程模式
- 恒功率 / 恒电流设定
- 读回电流、功率、报警

精确助记符必须以随货《RS-232 System interface operation instructions》为准。骨架只能写成：

```python
# 波特率、终止符、命令字符串必须来自 CNI 随货协议，禁止照抄本注释
import serial

ser = serial.Serial("COM3", baudrate=????, bytesize=8, parity="N", stopbits=1, timeout=1)
ser.write(b"<CNI_COMMAND>\r")
print(ser.readline())
ser.close()
```

### 1.6 不走串口的官方控制

同一份电源说明书给出硬件调制（后板拨到 Remote）：

- **TTL**：无信号时多为 CW；低电平最小/关，高电平最大。
- **模拟 0–5 V**：开路常为关；1 / 2 / 3 / 4 / 4.5 / 5 V 对应不同功率；说明书要求先处于恒流模式。
- 换 Local/Remote 前钥匙开关应在 OFF。

如果本系统只要「实验开始开、结束关、功率偶尔手调」，TTL/模拟比等协议更快落地，但不能替代状态回读。

### 1.7 向 CNI 索取时建议问清

联系：[sales@cnilaser.com](mailto:sales@cnilaser.com)，科研 0431-87020257，仪器 0431-89216068。建议一次问齐：

1. 铭牌完整型号、额定功率、电源是 `PSU-H-FDA` / `PSU-H-LED` / `PSU-SR` 还是 OEM。
2. 是否已购 RS-232 选件；没有的话能否补。
3. 《RS-232 System interface operation instructions》PDF：波特率、数据位、校验、停止位、终止符、全部命令与回包。
4. 「RS-232 set up file」Windows 版本与是否只支持某代电源。
5. 有没有内部/未上架的 Python、LabVIEW、C# 例程。
6. FDA 固定功率电源能否远程开关，还是只能面板+钥匙。

---

## 2. Cobolt `0532-05-01-0500-700`

### 2.1 型号解码（官方手册）

[Cobolt 05-01 手册 D0106-R（2025-04）](https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf) 给出编号格式：

```text
XXXX – 05 – 01 – XXXX – XXX
波长   系列   系列   功率   配置
```

因此 `0532-05-01-0500-700` 是：

| 段 | 值 | 含义 |
| --- | ---: | --- |
| 波长 | `0532` | 532 nm → 商品名 **Cobolt Samba™** |
| 系列 | `05-01` | 外置控制器的 05-01（不是一体机 05-iE） |
| 功率 | `0500` | **500 mW** |
| 配置 | `700` | **USB，CE / CDRH**（带钥匙开关、互锁） |

同一手册对配置码的定义：

| 后缀 | 接口 | 合规 |
| ---: | --- | --- |
| 500 | RS-232 | CE / CDRH |
| 600 | RS-232 | OEM（上电可自启动） |
| 700 | USB | CE / CDRH ← **本型号** |
| 800 | USB | OEM |

产品页 [Cobolt 05-01 Series](https://hubner-photonics.com/products/lasers/single-frequency-lasers/05-01-series/)：Samba 功率档为 0.5 / 1 / 1.5 / 1.8 W；单频、TEM00、线宽 < 1 MHz、噪声 < 0.1% rms。Samba 500 mW 在手册安全表中为 **Class IV**。

标准 CDRH 装箱：激光头、带钥匙控制器、钥匙、1 m 控制器电缆、**15 V / 6 A** 电源。头必须装在热阻 < 0.2 K/W 的热沉上（官方提到 `HS-04`）。

数据口在**外置控制器的 mini-USB**。`700` 走 USB 协议；具体以控制器迷你 USB 旁标签或 `glm?` 回读为准。

### 2.2 官方 Python：有，而且手册写明

手册 §6.2 原文指向 HÜBNER GitHub：<https://github.com/cobolt-lasers>。组织里和 Python 直接相关的是：

| 仓库 | 角色 | 版本/约束 |
| --- | --- | --- |
| [cobolt-lasers/pycobolt](https://github.com/cobolt-lasers/pycobolt) | **Official python package for Cobolt Lasers** | v0.2.2，Python ≥ 3.10，依赖 `pyserial>=3.5`，未上 PyPI，需从 Git 装 |
| [cobolt-lasers/samples](https://github.com/cobolt-lasers/samples) | 官方 `hello_laser`：枚举 COM、认激光、读序列号 | Python 3 + `pyserial`；另有 C++ |
| [cobolt-lasers/Micromanager](https://github.com/cobolt-lasers/Micromanager) | 官方 Micro-Manager 适配（Python） | 显微镜栈，本仓库一般不用 |

安装：

```text
python -m pip install "pyserial>=3.5"
python -m pip install git+https://github.com/cobolt-lasers/pycobolt.git
```

`pycobolt` 源码里，**05-01 走基类 `CoboltLaser`**（短命令 `@cob1` / `l0` / `p`）。子类 `Cobolt06*` 是 06 系列的 SCPI 风格，不要套到 Samba 05-01 上。

基类对 05-01 够用的方法：

| 方法 | 底层命令 | 作用 |
| --- | --- | --- |
| `CoboltLaser(port="COMx")` 或 `serialnumber=` | 打开 115200 串口 | 连接 |
| `list_lasers()` | 扫 COM | 枚举 |
| `turn_on()` | `@cob1` | 经预热后出光 |
| `turn_off()` | `l0` | 关光 |
| `is_on()` | `l?` | 是否出光 |
| `set_power(mW)` / `get_power()` | `p` / `pa?` | 设定/读内部测得功率（SDK 用 mW，线上是 W） |
| `constant_power()` / `constant_current()` | `cp` / `ci` | 恒功率 / 恒电流 |
| `set_current(mA)` / `get_current()` | `slc` / `i?` | 05-01 的电流在 SDK 里按 A 下发（mA/1000） |
| `interlock()` | `ilk?` | 0 闭合，1 断开 |
| `get_fault()` / `clear_fault()` | `f?` / `cf` | 故障 |
| `get_ophours()` | `hrs?` | 小时数 |
| `send_cmd(...)` | 任意手册命令 | 透传 |

最小例子（Windows COM 号按设备管理器改）：

```python
import pycobolt

laser = pycobolt.CoboltLaser(port="COM5")  # 或 serialnumber="..."
print(laser)                 # 序列号、型号、波长
print(laser.interlock())     # 必须为 0 才能出光
laser.turn_on()              # 约 60 s 恒流预热，再锁到设定功率
laser.set_power(100)         # 100 mW；单位是 mW
print(laser.get_power())
laser.turn_off()
laser.disconnect()
```

互锁曾断开后，手册要求先 `cf` 再 `@cob1`。CDRH（本型号 `700`）在部分故障后**只能拨钥匙**重新启动，软件清故障不够。

### 2.3 不装 SDK 也能用：公开串口协议

手册给出的串口参数对 USB 虚拟 COM 和真 RS-232 相同：

- 115200 baud，8 data bits，no parity，1 stop bit
- 命令以 **CR**（`\r`）结束；回包 **CR+LF**
- 大小写敏感；参数之间一个空格
- 设备从不主动上报，只应答；非法命令回 `Syntax error: illegal command`

05-01 常用命令（手册 §6.3）：

| 命令 | 作用 | 返回 |
| --- | --- | --- |
| `l?` | 是否出光 | `0` / `1` |
| `@cob1` | 开光（固定约 60 s 预热） | `OK` |
| `l0` | 关光 | `OK` |
| `p` / `p?` | 写/读设定功率 | 单位 **W** |
| `pa?` | 读内部实测功率 | W |
| `i?` / `glc?` / `slc` | 读实测电流、读/写设定电流 | A |
| `cp` / `ci` | 恒功率 / 恒电流 | `OK` |
| `ilk?` | 互锁 | `0` 好 / `1` 开 |
| `leds?` | 四只 LED 位图 | 0–15 |
| `f?` | 故障 | 0 无；1 温度；3 互锁；4 恒功率故障 |
| `cf` | 清故障 | `OK` |
| `sn?` / `hrs?` | 序列号 / 小时 | 字符串 |

`pycobolt.send_cmd` 会自动加 `\r`，并限制命令间隔约 100 ms。

### 2.4 需要什么驱动

本型号后缀 `700` = USB。

| 系统 | 驱动 |
| --- | --- |
| **Windows 10 / 11** | 插上后识别为串口设备并分配 COM。手册与[下载页](https://hubner-photonics.com/downloads/)都写 **不必再装 Cobolt USB 驱动**。Python 只看到 `COMx`。 |
| Windows 8 / 7 / XP | 要装 [HÜBNER 下载页](https://hubner-photonics.com/downloads/) 的 **Cobolt signed USB driver**，才会出现「Cobolt Laser …」虚拟 COM。安装说明：[Win7/XP](https://hubner-photonics.com/wp-content/uploads/2014/11/Installing-the-Cobolt-USB-Laser-Device-Driver-on-a-Windows-7-or-Windows-XP-Machine.pdf)。 |
| Linux | 通常是 USB CDC ACM（`/dev/ttyACMx`）。若发行版未自动加载，再查下载页驱动说明。 |
| 若误当成 RS-232 机（500/600） | **不要装 Cobolt USB 驱动**。用电脑串口，或装 **转接头厂商** 驱动。 |

官方 GUI **Cobolt Monitor™** 也从同一下载页获取，免安装解压即用，Win10/11 测过，需要 .NET 4.7.2。它每 5 s 搜 USB/RS-232 激光。Monitor 占着 COM 时，Python 会打不开同一口，调试请先退出 Monitor。

LabVIEW 官方封装同样在产品页 Software 栏。

### 2.5 第三方 Python

[pylablib Hubner Cobolt](https://pylablib.readthedocs.io/en/latest/devices/Hubner.html) 实现同一套串口协议，文档写明在 **06-01 + USB** 上测过，协议与 05-01 通用。对本仓库：**优先官方 `pycobolt`**，手册和 GitHub 都指向它；pylablib 作备选。

---

## 3. 和本仓库怎么接

现有仪器栈（`README.md`、`backend/app/services/instrument_manager.py`、`frontend/src/pages/DevicePage.jsx`）：

- 锁相：`zhinst-toolkit` + LabOne
- 微波：`PyVISA`
- 能力徽章只有上述两个；**没有激光、也没有 `pyserial`**

ODMR 对 532 nm 泵浦通常是：实验前开光并等到功率锁定，扫描/跟踪期间保持 CW，停实验后关光并记功率/互锁/小时数。这正好落在 Cobolt 官方命令集里。CNI 若只有面板或模拟口，也可以先不进 Python，只把「激光已开」当作实验前置检查。

建议接入顺序：

1. **Cobolt**：`pyserial` + `pycobolt` → 后端 `LaserConnect`（COM 或序列号）→ 开/关、设功率、读 `ilk?`/`f?`/`pa?` → 设备页增加激光卡片。互锁和 Class IV 安全必须进 UI。
2. **CNI**：先读电源铭牌。无 RS-232 就用 TTL/模拟或保持手动。有 RS-232 则向 CNI 要协议，再写薄封装，**不要假想命令与 Cobolt 相同**。
3. 两台不要共用一个「通用激光驱动」基类去猜协议；最多共享「开/关/功率/状态」的后端接口形状。

---

## 4. 现场核对清单

### Cobolt `0532-05-01-0500-700`

1. 控制器 mini-USB 旁标签是否为 USB（与 `700` 一致）。
2. Win10/11：设备管理器是否出现新 COM；若在「其它设备」里叫 Cobolt Laser 且无驱动，再去下载页装官方 USB 驱动。
3. 退出 Cobolt Monitor 后：

```python
import pycobolt
print(pycobolt.list_lasers())
```

4. 确认热沉、互锁短路环、钥匙在 ON，再 `turn_on()`。
5. `set_power` 的单位是 **mW**；手册裸命令 `p` 的单位是 **W**。

### CNI MGL-U-532

1. 拍下激光头与电源铭牌（完整型号、功率、`PSU-H-*`）。
2. 后板有没有 DB9；菜单有没有 RS-232。
3. 向 `sales@cnilaser.com` 要该电源的协议 PDF 和「RS-232 set up file」。
4. 未拿到协议前，不要把 CNI 写进 `instrument_manager.py`。
5. 若只有模拟/TTL，评估是否用现有 Zurich Aux 或独立 DAQ 做开关，而不是串口。

---

## 5. 资料来源

### CNI

- [MGL-U Series 规格书](https://www.cnilaser.com/PDF/MGL-U%20Series.pdf)
- [MGL-U Series (500–570 nm)](https://cnilaser.com/PDF/MGL-U%20Series%20(500-570nm).pdf)
- [MGL-U-xxx-OEM](https://www.cnilaser.com/PDF/MGL-U-xxx-OEM%20Series.pdf)
- [532 nm 产品总览（含 MGL-U-532）](http://www.cnilaser.com/C-high_stability_laser532.htm)
- [PSU-III-LCD 操作说明（RS-232 模式）](https://www.cnilaser.com/PDF/PSU-III-LCD_manual.pdf)
- [CNI Laser Power Supply（RS-232 选件表述）](https://www.cnilaser.com/Laser-Power-Supply.htm)

### Cobolt / HÜBNER

- [05-01 产品页](https://hubner-photonics.com/products/lasers/single-frequency-lasers/05-01-series/)
- [05-01 手册 D0106-R，2025-04](https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf)
- [软件与 USB 驱动下载](https://hubner-photonics.com/downloads/)
- [Win7/XP USB 驱动安装说明](https://hubner-photonics.com/wp-content/uploads/2014/11/Installing-the-Cobolt-USB-Laser-Device-Driver-on-a-Windows-7-or-Windows-XP-Machine.pdf)
- [官方 pycobolt](https://github.com/cobolt-lasers/pycobolt)（README、`setup.cfg` v0.2.2、`pycobolt.py`）
- [官方 samples](https://github.com/cobolt-lasers/samples)
- [官方 GitHub 组织](https://github.com/cobolt-lasers)
- [pylablib Hubner Cobolt](https://pylablib.readthedocs.io/en/latest/devices/Hubner.html)

### 本仓库

- `README.md`（仪器现状）
- `requirements.txt`（无 `pyserial` / `pycobolt`）
- `frontend/src/pages/DevicePage.jsx`（只连锁相与微波）
- `backend/app/services/instrument_manager.py`

---

## 6. 调研边界

- 未连接真实激光器，结论来自厂商手册、官网和官方源码，不是上机实测。
- 未在公开渠道找到 CNI 的波特率与指令表；第 1 节因此不编造命令。
- `pycobolt` 仍标「under development」；05-01 短命令在手册与基类中稳定，06 系列子类与本型号无关。
- 用户未给出 CNI 额定功率和电源型号；`PSU-H-FDA` 与 `PSU-H-LED` 的可编程性差一档。
