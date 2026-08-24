# 532 nm 泵浦激光器 Python 可控性调研

**对象**：CNI（长春新产业）`MGL-U-532` ／ Cobolt（HÜBNER Photonics）`0532-05-01-0500-700`
**仓库**：`odmr_repo`（NV Measurement Console / cw-30）
**日期**：2026-08-24
**目的**：确认两款 532 nm 泵浦源**是否有厂商官方的 Python 控制库**、**需要装什么驱动**，以及接入本仓库测量后端的可行路径。
**证据来源**：厂商手册／数据表 PDF 原文 + 厂商 GitHub 源码审计（逐条见 §9 参考资料）。所有结论均标注了「已确证 / 待硬件验证」。

---

## 1. 结论速览

| 项目 | Cobolt `0532-05-01-0500-700` | CNI `MGL-U-532` |
| --- | --- | --- |
| 厂商官方 Python 库 | **有** — `pycobolt`（Cobolt AB 官方，MIT） | **没有** |
| 官方 Python 示例 | 有 — `cobolt-lasers/samples` | 无 |
| 官方其他语言/软件 | Cobolt Monitor™ GUI、LabVIEW、Micro-Manager 适配器 | Windows 上位机软件（随机附带） |
| 数字控制物理层 | USB（虚拟串口，本机型 `700` = USB 配置） | RS-232，**选配项**，仅部分电源支持 |
| 协议 | 公开，手册第 6 章完整命令表 | **不公开**，需向 CNI 索取协议文档 |
| Python 侧依赖 | `pyserial >= 3.5` | `pyserial`（协议自行实现） |
| Windows 驱动 | Win10/11 免驱自动识别；Win8 及更早需 Cobolt 签名 USB 驱动 | USB-RS232 转换线的芯片驱动（FTDI/CP210x/PL2303） |
| 可软件设功率 | **可以**（恒功率 `p`／恒流 `slc`） | 可以，**前提**是电源带 RS232 选件（`PSU-H-LED`/`PSU-SR`/`PSU-SR-OEM`） |
| 可软件开关光 | **可以**（`@cob1` / `l0`） | 取决于协议实现；另有 TTL 硬线可用 |
| 快速调制输入 | **无**（无模拟/TTL 调制口） | 选配 TTL/模拟，DC–1 kHz / 1–10 kHz / 10–30 kHz（另有至 1 MHz 选项） |
| 无人值守友好度 | 中（CDRH 钥匙开关 + 联锁只能手动复位） | **低**（需人工在前面板切到 RS-232 模式才能通讯） |

**一句话结论**：
**Cobolt 有官方 Python（`pycobolt`），协议完全公开，是两者中唯一「拆箱即可脚本化」的**；
**CNI 没有官方 Python，只有 Windows 上位机 + 需要索取的 RS232 协议文档，且 RS232 本身是选配**。

两者都不适合做 NV 脉冲序列的光开关（见 §6.2），CW-ODMR（本仓库当前的测量模式）则都够用。

---

## 2. 型号解码

### 2.1 Cobolt `0532-05-01-0500-700`

按 05-01 系列数据表的编号规则 `XXXX–05–01–XXXX–XXX` 逐段拆解：

| 字段 | 值 | 含义 |
| --- | --- | --- |
| 波长 | `0532` | 532 nm，产品名 **Cobolt Samba™**，实测中心波长 532.1 ± 0.3 nm |
| 系列 | `05-01` | 05-01 Series，单频（single-frequency）DPSS，**外置控制器** |
| 功率 | `0500` | 标称输出 500 mW（Class IV / IEC 4 类） |
| 配置 | `700` | **Gen 5b 控制器 + USB + CE/CDRH 合规** |

配置码对照（2026-01 数据表 D0350-U）：

```
500 = Gen 5b 控制器, RS-232, CE/CDRH      600 = Gen 5b 控制器, RS-232, OEM
700 = Gen 5b 控制器, USB,    CE/CDRH      800 = Gen 5b 控制器, USB,    OEM
1100 = 集成电子学(05-iE), CE/CDRH         1200 = 集成电子学(05-iE), OEM
```

**这两条推论对后续控制策略影响最大**：

1. `700` 是 **USB** 配置 → 电脑侧看到的是虚拟 COM 口，不需要 RS-232 转接线。
2. `700` 是 **CDRH 合规版而非 OEM 版** → 控制器带钥匙开关，且手册明确写：OEM 专属命令（`l1` 手动开光、`@cobas` 关闭自启动、`@cobasdr` Direct Input）在 CDRH 机型上不可用；联锁被打开后 **只能靠转钥匙复位**，软件的 `cf` + `@cob1` 恢复流程不适用。

### 2.2 CNI `MGL-U-532`

来自 `MGL-U series (500-570nm)` 数据表（`MGL-U%20Series%20(500-570nm).pdf`）：

| 参数 | 值 |
| --- | --- |
| 波长 | 532 ± 1 nm |
| 工作模式 | CW |
| 输出功率 | 1–500 mW ／ 1000–1500 mW（中文页另标 OEM 款 300–1500 mW） |
| 功率稳定性 | rms 4 h ±3 °C：<2%、<1%，**<0.5% 为选配** |
| 横模 / M² | TEM00 / <1.2 |
| 光斑直径 / 发散角 | <1.0 mm（1/e²）／ <1.5 mrad |
| 预热时间 | <5 min |
| 调制 | **选配**：DC–1 kHz、1–10 kHz、10–30 kHz 三档可选；TTL 与模拟均为选配 |
| 电源（100–240 VAC） | `PSU-H-FDA` / `PSU-H-LED` / `PSU-SR` |
| 电源（12 VDC） | `PSU-SR-OEM`（12 V/25 A） |

数据表脚注是关键：

- 脚注 3（`PSU-H-FDA`）：**Fixed output power** — 功率固定，不可调。
- 脚注 4（`PSU-H-LED` / `PSU-SR` / `PSU-SR-OEM`）：**Output power adjustable 10–100%；RS232 control optional**。

→ **能不能用电脑控制，完全取决于随机配的是哪个电源、以及当初有没有勾选 RS232 选件。** 第一步必须先看电源型号铭牌和后面板有没有 RS-232（DB9）座。

---

## 3. Cobolt：官方 Python 栈

### 3.1 `pycobolt`（官方库，存在且可用）

| 项 | 值 |
| --- | --- |
| 仓库 | <https://github.com/cobolt-lasers/pycobolt> |
| 归属 | GitHub 组织 `cobolt-lasers` = Cobolt AB / HÜBNER Photonics 官方 |
| 版本 | `0.2.2`（`setup.cfg`） |
| 许可 | MIT（`License :: OSI Approved :: MIT License`），版权 Cobolt AB 2021 |
| Python | `>= 3.10` |
| 依赖 | `pyserial >= 3.5`（唯一依赖） |
| **是否在 PyPI** | **不在**。`pip download pycobolt` 返回 `No matching distribution found` |

安装只能走 git：

```bash
python -m pip install git+https://github.com/cobolt-lasers/pycobolt.git
```

最小用法：

```python
import pycobolt

laser = pycobolt.CoboltLaser(port="COM5")   # 也可用 serialnumber="..." 自动搜口
laser.constant_power(200)                   # 进入恒功率模式，200 mW
print(laser.get_power())                    # 读内部功率计，单位 mW
laser.turn_off()
laser.disconnect()
```

`pycobolt` 还支持 `with` 语句，退出时自动 `turn_off()` + `disconnect()`。

### 3.2 `pycobolt` 类结构与 05-01 的匹配度（源码审计）

`pycobolt.CoboltLaser._classify_()` 只针对 `-06-` 型号切换子类：

```python
if re.search("-06-.*-(1\d{3})(|-C)$", self.modelnumber):   self.__class__ = Cobolt06
elif re.search("-06-0.*(|-C)$", self.modelnumber):          self.__class__ = Cobolt06MLD
elif re.search("-06-(5|9).*-(\d{3})(|-C)$", ...):           self.__class__ = Cobolt06DPL
```

`-05-01-` 不匹配任何分支，**保留在基类 `CoboltLaser`**。这是好事：基类用的正是 05-01 的命令集和单位约定。

| `pycobolt` 基类方法 | 发出的命令 | 05-01 手册是否记载 | 单位处理 |
| --- | --- | --- | --- |
| `turn_on()` | `@cob1` | ✅ | — |
| `turn_off()` | `l0` | ✅ | — |
| `is_on()` | `l?` | ✅ | — |
| `set_power(mW)` | `p <W>` | ✅ | mW → W ✅ 正确 |
| `get_power_setpoint()` | `p?` | ✅ | W → mW ✅ |
| `get_power()` | `pa?` | ✅ | W → mW ✅ |
| `constant_power(mW)` | `p <W>` + `cp` | ✅ | ✅ |
| `constant_current(mA)` | `slc <A>` + `ci` | ✅ | mA → A ✅（基类路径） |
| `get_current()` | `i?` | ✅ | A→mA **未换算，见下** |
| `get_current_setpoint()` | `glc?` | ✅ | 同上 |
| `interlock()` | `ilk?` | ✅ | — |
| `get_fault()` / `clear_fault()` | `f?` / `cf` | ✅ | — |
| `get_ophours()` | `hrs?` | ✅ | — |
| `get_mode()` / `get_state()` | `gam?` / `gom?` | ❌ 未记载 | — |
| `_identify_()`（构造时必跑） | `gfv?` → `sn?` → `glm?` | **`gfv?`/`glm?` 未记载** | — |

### 3.3 三个必须提前知道的 `pycobolt` 落地风险

这三条来自源码与手册的交叉比对，都会在**第一次连真机时**立刻暴露，建议下单/到货前就有预案。

**风险 A（最高）：`_identify_()` 可能直接拒连。**
`CoboltLaser.__init__` → `connect()` → `_identify_()`，第一条命令是 `gfv?`：

```python
firmware = self.send_cmd("gfv?")
if "error" in firmware.lower():
    self.disconnect()
    raise RuntimeError("Not a Cobolt laser")
```

而 05-01 手册第 6.3 节的命令表里**没有 `gfv?`，也没有 `glm?`**；手册同时写明「若收到无法解析的命令，回复 `Syntax error: illegal command`」。该字符串含 `error` → 触发 `RuntimeError("Not a Cobolt laser")` 并关闭串口。
旁证：pylablib 的 `Hubner.Cobolt` 用 `gsn?`/`glm?`/`gcn?`/`gfv?`，其文档注明「在 **06-01** 系列 USB 连接上测试过」——这组命令属于 06-01/Gen 6 时代。
→ **判定：待硬件验证。** Gen 5b 控制器可能实现了未写进手册的 `gfv?`。验证方式见 §7 探测工具。
→ 兜底：`glm?` 若失败，`self.modelnumber` 会是 `None`，随后 `set_current()` 里的 `"-08-" in self.modelnumber` 会抛 `TypeError`。所以就算 `gfv?` 通过，也要确认 `glm?` 通过。

**风险 B：CDRH 机型的能力边界。**
`700` = CDRH。手册明确：`l1`、`@cobas`、`@cobasdr` 为 OEM 机型专属；联锁开路后「For CDRH models, toggling the key switch is the only way to re-start」。
→ 软件能做：开光 `@cob1`、关光 `l0`、设功率/电流、读全部状态。
→ 软件**不能**做：关闭自启动、Direct Input 硬线开关、联锁跳闸后的远程复位。后端必须把「联锁/钥匙」当成需要人工干预的终止态，不要写自动重试循环。

**风险 C：一次只能一个程序占用。**
Micro-Manager 官方适配器页面写明「Cobolt lasers can only be connected to one program at a time」；05-01 手册也警告连接状态下不可拔线，否则可能需要重启电源。
→ 后端跑起来时**不能**同时开着 Cobolt Monitor™。这一点要写进操作规程，和本仓库锁相/微波仪器的独占逻辑一致。

**附带发现（官方示例本身的坑）**：`cobolt-lasers/samples` 里的 `python/hello_laser.py` 用 `baud = 112500` 和 `command = "gsn?"`。对 05-01 两者都不对——应为 **115200** 和 **`sn?`**。这个示例是跨全系列的通用演示，别直接照抄。

### 3.4 Cobolt 05-01 完整串口协议（手册原文整理，可据此自写驱动）

链路参数：

| 项 | 值 |
| --- | --- |
| 波特率 | **115200**（出厂固定） |
| 数据位 / 停止位 / 校验 | 8 / 1 / None |
| 硬件流控 | 不支持 |
| 命令结束符 | `CR`（`\r`） |
| 应答结束符 | `CR + LF`（`\r\n`） |
| 大小写 | **区分大小写** |
| 参数分隔 | 单个空格（ASCII 32） |
| 通讯发起方 | 只有主机；设备从不主动发送，每条命令必有一个应答 |
| 非法命令应答 | `Syntax error: illegal command` |

命令表：

| 命令 | 功能 | 参数 / 返回 |
| --- | --- | --- |
| `l?` | 读开关光状态 | `0` = OFF，`1` = ON |
| `@cob1` | 开光 | 强制走固定预热相（标称 60 s 恒流），即使自启动已禁用 |
| `l0` | 关光 | — |
| `l1` | 手动开光 | **仅 OEM 机型**，需先禁用自启动 |
| `p?` | 读功率设定值 | 功率（**W**） |
| `p <W>` | 设功率 | 功率（**W**） |
| `pa?` | 读内部实测功率 | 功率（**W**） |
| `i?` | 读实际驱动电流 | 电流（**A**） |
| `glc?` | 读驱动电流设定值 | 电流（**A**） |
| `slc <A>` | 设驱动电流 | 电流（**A**） |
| `cp` | 进入恒功率模式 | — |
| `ci` | 进入恒流模式 | — |
| `ilk?` | 读联锁状态 | `0` = 闭合(OK)，`1` = 开路 |
| `leds?` | 4 个 LED 位图 | `Int[0:15]`，bit0 POWER ON／bit1 LASER ON／bit2 LASER LOCK／bit3 ERROR |
| `f?` | 读故障码 | `0` 无故障／`1` 温度错误／`3` 联锁开路／`4` 恒功率故障 |
| `cf` | 清故障 | — |
| `sn?` | 读序列号 | 序列号 |
| `hrs?` | 读累计运行小时 | 小时 |
| `@cobas <0/1>` / `@cobas?` | 使能/禁用自启动 | **仅 OEM** |
| `@cobasdr <0/1>` / `@cobasdr?` | 使能/禁用 Direct Input | **仅 OEM** |

> 注意单位：协议里功率是 **W**、电流是 **A**（不是 mW/mA）。`pycobolt` 基类已代为换算成 mW/mA；自写驱动时别漏。
>
> 手册推荐：「Cobolt 05-01 Series 建议在恒功率模式下运行以保证全性能规格」，且「规格仅在恒功率模式、100% 标称功率下保证」。对 ODMR 意味着——降功率跑会牺牲已标定的噪声指标。

### 3.5 驱动与接线

**USB 配置（本机型）**

- 数据口：外置控制器上的 **mini-USB**；随机附带通讯线。
- Windows 10/11：**免驱**，自动识别为虚拟串口并分配 COM 号。
- Windows 8 及更早：需装 **Cobolt 签名 USB 驱动**（hubner-photonics.com 下载），设备管理器里显示为 `Cobolt Laser Driver`。
- USB 标识：**Vendor ID `0x25DC`，Product ID `0x03F2`**，标识串里还含 COM 号与激光器序列号。
  （该 VID/PID 出自 Cobolt Tor XS 手册的 USB 章节，属 Cobolt 通用 USB 数据口；本机型请用 `lsusb` / 设备管理器实测确认。）
- Linux：识别为虚拟串口。若内核未自动绑定，用 `new_id` 或 udev 规则挂到 `ftdi_sio` / `cp210x`：
  ```
  ACTION=="add", ATTRS{idVendor}=="25dc", ATTRS{idProduct}=="03f2", \
    MODE="0660", GROUP="dialout", SYMLINK+="cobolt_laser"
  ```

**若换成 RS-232 配置（`500`/`600`）** — 不要装 Cobolt USB 驱动，改装 USB↔RS232 转换线自身的芯片驱动。控制器 I/O 口 pin 4 = RS-232 TX，pin 5 = RS-232 RX，pin 1–2 = 远程联锁，pin 11 = 钥匙开关，pin 12 = Direct Input。

**其他官方软件**

| 名称 | 说明 |
| --- | --- |
| Cobolt Monitor™ | 官方 GUI。6.2.0.0（2025-06）声称兼容全系列；另有针对 04-01/05-01 的 gen 4/5、gen 5b 专版。需 .NET 4.7.2，仅 Windows 10/11 测试过 |
| LabVIEW | 官方在 05-01 产品页提供 LabVIEW 集成 |
| Micro-Manager `CoboltOfficial` | **只支持 06-01 / Skyra / C-FLEX，且仅 Windows** — **不覆盖 05-01** |

---

## 4. CNI：没有官方 Python

### 4.1 结论与依据

反复检索 CNI 官网、GitHub、PyPI 与第三方仪器驱动集合，**未发现任何 CNI 官方 Python 库或官方 SDK/DLL 用于激光器控制**（CNI 有为**光谱仪**产品线提供 `SpectrometersControlLTG.dll`，但那是另一条产品线，不适用于激光器）。主流开源仪器驱动库也没有 CNI 激光器类：pylablib 有 `Hubner.Cobolt` 但没有 CNI。

CNI 官方给出的控制路径只有两条：

1. **随机 Windows 上位机软件** + 一个「RS-232 set up file」；
2. **RS232 通讯协议文档**（`RS-232 System interface operation instructions`），随选件提供 / 向 `sales@cnilaser.com` 索取。CNI 电源页的中文描述即为「集成RS232选项，**提供通信协议**」。

→ **Python 控制是可行的，但需要自己用 `pyserial` 按协议文档实现**，属于「有协议、自己写驱动」而不是「厂商给库」。

### 4.2 RS232 是选配，而且不是每个电源都有

- `MGL-U` 数据表脚注 4 明确：`PSU-H-LED` / `PSU-SR` / `PSU-SR-OEM` 才是「功率 10–100% 可调；**RS232 control optional**」。
- `PSU-H-FDA` 是脚注 3 的 **fixed output power**，功率固定，谈不上软件调功率。
- **实证**：CNI 官网当前公开的 `PSU-H-LED` 操作说明（`PDF/PSU-H-LED.pdf`）**通篇没有 RS-232 字样**——只有主电源、钥匙开关、旋钮、联锁、TTL/模拟 BNC 信号口和 Local/Remote 拨杆。也就是说**标准版 PSU-H-LED 没有数字接口**。
- 带 RS-232 座的是 LCD 面板系列，例如 `PSU-III-LCD`：后面板明确列出 `RS-232 connector`，前面板主菜单里有第三项 `Menu 3-3 RS-232`。

→ **到货第一件事：确认电源型号，并检查后面板是否真有 RS-232（DB9）座。** 没有就只剩 TTL/模拟硬线这条路。

### 4.3 RS232 模式的操作约束（对无人值守很不友好）

`PSU-III-LCD` 操作手册第 5 节原文要点：

> You should install the "RS-232 set up file" before use it.
> Only when the laser is off, users can communicate with the upper computer.
> Turn on the laser, then choose RS-232 working mode in the main menu. …
> At this time, the laser works under the RS-232 working mode, the laser can be controlled by software.
> Press MENU button to stop communication … The connection is cut.

翻译成工程约束：

1. 通讯前要先装厂商的「RS-232 set up file」。
2. **必须有人在前面板把电源切到 `Menu 3-3 RS-232` 模式**（屏幕显示 `RS-232 / LINKING...`），软件才能接管。这一步无法远程完成。
3. 按 `MENU` 会直接切断通讯。
4. 前面板的功率/电流模式（`LASER PWR. MODE` / `LASER CUR. MODE`）与 RS-232 模式是**互斥的菜单分支**——进了 RS-232 就不再走旋钮设定那套。

→ 长时段自动测量（本仓库的 8 h 电流跟踪场景）要预先把「进 RS-232 模式」写进开机检查表；断电重启后需要人工重新进入该模式。

### 4.4 调制与硬线控制（不需要 RS232 就能用的部分）

来自 `PSU-III-LCD` / `PSU-H-LED` 手册：

- **Local/Remote 拨杆**：`Local` = 纯 CW，外部信号无效；`Remote` = 外部触发生效。
- **TTL 调制**（选配）：拨杆 `TTL+` 高电平出光、低电平灭光；`TTL-` 极性反转。无信号（引线开路）时**保持 CW**。
- **模拟调制**（选配）：0–5 VDC 决定功率；**无信号时激光不出光**；需把激光器设为恒流模式。
- 频段选项：DC–1 kHz / 1–10 kHz / 10–30 kHz 三档选其一；CNI 532 nm 高稳定性产品页另列「高频调制高至 1 MHz」选项。
- BNC 信号口，两根引线（红 +、黑 −）。

→ **一个务实结论**：如果只需要「开/关光 + 设功率」，`PSU-H-LED` 的 **模拟调制口（0–5 V）** 配一路 DAC 输出，效果等价于软件调功率，而且**不依赖 RS232 选件、不需要人工切面板模式**。本仓库已经在用 Zurich Instruments 锁相的 AUX 输出（`aux_output_channel` / `aux_output_offset_v`，见 `backend/app/schemas/instruments.py`），现成可用——这是 CNI 侧成本最低的可编程控制方案。

### 4.5 驱动与接线

- 物理层：DB9 RS-232。现代主机没有原生串口 → 用 **USB↔RS232 转换线**，装转换芯片自己的驱动（FTDI `ftdi_sio` / CP210x / PL2303）。CNI 有些整机方案直接随机附 "USB to RS232 cable"。
- 串口参数（**未确证**）：CNI 公开文档没有给波特率/校验/结束符。必须从协议文档取，或用 §7 的探测工具扫。常见候选 9600 / 19200 / 115200，8N1。
- 联锁：拔掉 interlock 插头（或断开短接线）即停机；恢复后要**重新上主电源并转钥匙开关**才能重启。
- 安全链：主电源开关 → 钥匙开关 → （`PSU-H-LED` 还有急停按钮）。

### 4.6 向 CNI 索取清单（采购/技术支持对接用）

发给 `sales@cnilaser.com` 时把**激光器序列号**一起给，CNI 的协议按批次/固件不同：

1. `RS-232 System interface operation instructions`（RS232 协议文档）——含**完整命令表、波特率、校验、结束符、应答格式**。
2. 「RS-232 set up file」到底是什么：驱动？上位机安装包？还是电源固件配置文件？
3. 本机的电源型号，以及**出厂有没有勾选 RS232 选件**；没有的话能否返厂加装。
4. 有没有 **DLL / LabVIEW VI / Python 示例**（问一下，官网没有不代表技术支持手里没有）。
5. 调制选件的实际档位（DC–1 kHz？10–30 kHz？1 MHz？）与 TTL 极性（`TTL+`/`TTL-`）。
6. RS-232 模式能否**掉电保持**，或者能否出厂设成开机即进 RS-232 模式（解决 §4.3 的人工切换问题）。
7. DB9 引脚定义（哪几脚是 TX/RX/GND）。

---

## 5. 需要什么驱动 — 汇总清单

### 5.1 Cobolt（USB 配置）

| 层 | 需要装什么 |
| --- | --- |
| 操作系统驱动 | Win10/11：**无需**（免驱虚拟串口）。Win8/7/XP：Cobolt 签名 USB 驱动。Linux：一般自动；必要时 udev + `ftdi_sio`/`cp210x` `new_id` |
| Python 依赖 | `pyserial >= 3.5` |
| Python 库 | `pycobolt`（git 安装）**或**按 §3.4 命令表自写 ~150 行驱动 |
| 可选 GUI | Cobolt Monitor™（需 .NET 4.7.2）——调试期有用，**正式采集时必须关掉**（§3.3 风险 C） |

### 5.2 CNI（RS232 选件）

| 层 | 需要装什么 |
| --- | --- |
| 操作系统驱动 | USB↔RS232 转换线的芯片驱动（FTDI / CP210x / PL2303） |
| 厂商文件 | CNI 的「RS-232 set up file」+ 上位机软件 |
| Python 依赖 | `pyserial` |
| Python 库 | **无官方库**，按协议文档自写 |
| 前置人工动作 | 前面板切到 `Menu 3-3 RS-232` 模式 |

### 5.3 本仓库当前环境的缺口

`requirements.txt` 现在是：

```
fastapi>=0.115   numpy>=1.26   openpyxl>=3.1   pydantic>=2.7
pyvisa>=1.14     pyvisa-py>=0.7   uvicorn[standard]>=0.30   zhinst-toolkit>=0.7
```

实测（`python -c "import serial"`）：**`pyserial` 未安装**。

两条影响：

1. 接任何一款激光器都要先加 `pyserial>=3.5`。
2. `pyvisa-py` 的 **ASRL（串口）后端本身就依赖 `pyserial`**。其 `pyvisa_py/serial.py` 顶部是

   ```python
   try:
       import serial
       from serial.tools.list_ports import comports
   except ImportError as e:
       Session.register_unavailable(
           constants.InterfaceType.asrl, "INSTR",
           "Please install PySerial (>=3.0) to use this resource type.\n%s" % e,
       )
       raise
   ```

   → 缺 `pyserial` 时 ASRL 接口被注册为 **unavailable**，`open_resource("ASRL3::INSTR")` 直接失败。加上 `pyserial` 后，`InstrumentManager` 里已有的 `self.rm = pyvisa.ResourceManager()` 就能直接开串口，与微波源共用同一套资源管理器。

   **本分支已把 `pyserial>=3.5` 加进 `requirements.txt`**（纯 Python wheel，离线打包友好）。

**离线打包注意**：`OFFLINE_SETUP.md` 的流程是 `pip download -r requirements.txt -d offline-bundle\python-wheels` 再 `pip install --no-index`。`pycobolt` 只有 git 源、**没有 PyPI wheel**，会打断这条离线链路。

→ **建议**：不把 `pycobolt` 写进 `requirements.txt`。只加 `pyserial>=3.5`（有 wheel，离线友好），驱动层按 §3.4 自写或**内联复制** `pycobolt` 源码（MIT 许可，允许，保留版权声明即可）。顺带绕开 §3.3 风险 A 的 `gfv?` 硬握手。

---

## 6. 对本仓库 ODMR 的具体意义

### 6.1 CW-ODMR（当前测量模式）：两者都够用，Cobolt 噪声更优

本仓库走的是 **CW-ODMR + 锁相检测**：微波 FM 调制（`fm_deviation_hz` 默认 3 MHz、`fm_rate_hz` 10 kHz），锁相解调频率默认 13.7 kHz，读 X/Y/R（`backend/app/schemas/instruments.py`）。这条链路里激光只需要**安静的恒功率 CW**，不需要快速开关。

关键是**激光幅度噪声会直接进锁相通带**：

| | Cobolt Samba 532 | CNI MGL-U-532 |
| --- | --- | --- |
| 强度噪声 | 数据表宣称 ultra-low，**低至 <0.1%** | — |
| 功率稳定性 | 单频、宽温稳定 | rms 4 h：<2% / <1%，**<0.5% 选配** |
| 谱纯度 | 单频，超窄线宽，长相干长度 | 未标（DPSS 多纵模常见） |

→ 双峰跟踪对谷底噪声很敏感（参见 `backend/tests/test_valley_floor_noise.py`、`docs/dual_peak_current_tracking_research.md` 里 0.2S @1%In 要求 δ(Δf) ≲ 57 kHz）。**Cobolt 在噪声指标上有实质优势**；选 CNI 建议**务必勾选 <0.5% 稳定性选件**。

### 6.2 脉冲 ODMR：两者都不行，必须外加 AOM

| | 最快调制能力 | 能否做 NV 脉冲序列 |
| --- | --- | --- |
| Cobolt 05-01 | **没有任何调制输入**。控制器 I/O 只有联锁、RS-232 TX/RX、LED 状态、钥匙、Direct Input；手册明确 Direct Input「只控制开关状态，不能用于调制输出功率」 | ❌ |
| CNI MGL-U-532 | TTL/模拟选配，DC–30 kHz（另有至 1 MHz 选项） | ❌（脉冲序列需 ~10–100 ns） |

→ 将来要做 Rabi / Ramsey / 回波，**必须外置 AOM（如 80 MHz 声光调制器 + 驱动器）或 EOM**，由脉冲发生器直接门控。这属于光路硬件预算，不是靠换激光器型号或写驱动能解决的。可以顺带留意 CNI「AOM 控制」是其多波长系统的公开选项之一。

### 6.3 接入 `InstrumentManager` 的建议路径

现有模式（`backend/app/services/instrument_manager.py`）：微波源走 `pyvisa`（`self.rm.open_resource(request.address)`），锁相走 `zhinst.toolkit.Session`，两者都是「顶层 `try: import` + 失败置 `None`」的软依赖 + 一份 `*_state` 字典 + `/api/instruments` 路由。

激光器照抄这套即可，具体建议：

1. **软依赖**：`try: import serial / except: serial = None`，和 `pyvisa`/`zhinst` 一致；未装时后端仍能起（`/api/system` 已在上报 `"pyvisa": pyvisa is not None`，加一项 `"pyserial"`）。
2. **schema**：`backend/app/schemas/instruments.py` 加 `LaserConnectRequest`（`port`、`baudrate=115200`、`vendor: Literal["cobolt_05_01","cni_rs232"]`）与 `LaserConfigRequest`（`mode: Literal["constant_power","constant_current"]`、`power_mw`、`current_ma`、`output_enabled`）。
3. **状态机**：把「联锁开路 / 钥匙 OFF / `f?` 非 0」建模成**需要人工干预的终止态**，不做自动重试（§3.3 风险 B）。
4. **独占**：激光器串口按独占资源管理，禁止与 Cobolt Monitor 并行（§3.3 风险 C）。
5. **不做**闭环功率伺服。恒功率模式已由激光器内部光反馈环维持；上层再套一层 PID 只会和 §3.4 的「规格仅在恒功率 100% 保证」打架。
6. **CNI 的低成本替代**：先不做 RS232，直接用锁相 AUX 输出（`aux_output_offset_v`）驱动 CNI 的 0–5 V 模拟调制口（§4.4）。少一个驱动、少一个人工步骤。

---

## 7. 配套探测工具

调研里有两处**只能靠真机确认**的空白：

- Cobolt：Gen 5b 控制器到底认不认 `gfv?` / `glm?`（决定 `pycobolt` 能不能直接用）；
- CNI：波特率、结束符、命令格式完全未知。

为此在 `scripts/laser_control/` 放了一个离线可跑、到货即用的探测工具：

```bash
# 无硬件：对内置模拟器自检（CI/离线可跑）
python -m scripts.laser_control.probe --simulate cobolt-05-01
python -m scripts.laser_control.probe --simulate cobolt-06-01
python -m scripts.laser_control.probe --simulate cni-linking

# 有硬件：列串口
python -m scripts.laser_control.probe --list

# 有硬件：跑 Cobolt 05-01 能力矩阵，直接回答风险 A
python -m scripts.laser_control.probe --port COM5 --vendor cobolt

# 有硬件：CNI 波特率/结束符扫描，输出原始字节
python -m scripts.laser_control.probe --port COM7 --vendor cni --scan-baud
```

`--vendor cobolt` 会逐条发 §3.4 的命令并给出「支持 / 语法错误 / 无应答」矩阵，末尾直接判定 `pycobolt` 兼容性。详见 `scripts/laser_control/README.md`。

---

## 8. 选型与行动建议

**如果两台都已在手**：用 **Cobolt 做泵浦**（噪声/单频指标更好、协议公开、有官方 Python），CNI 留作备份或次要光路。

**如果还在选**：CW-ODMR 场景 Cobolt 明显更省事——`pycobolt` + 免驱 USB，当天就能脚本化；CNI 要走「确认电源型号 → 索取协议 → 自写驱动 → 每次开机人工切 RS-232 模式」四步。

**行动清单**

- [ ] 抄下 Cobolt 控制器铭牌型号，确认末段是 `700`（USB/CDRH）。
- [ ] Cobolt 接 USB，Win10/11 下确认设备管理器出现 COM 口（`lsusb` 期望 `25dc:03f2`）。
- [ ] 跑 `probe --port COMx --vendor cobolt`，确认 `gfv?`/`glm?` → 决定用 `pycobolt` 还是自写驱动（§3.3 风险 A）。
- [ ] 抄下 CNI 电源型号，检查后面板有没有 RS-232（DB9）座（§4.2）。
- [ ] 按 §4.6 清单向 CNI 索取协议文档。
- [x] `requirements.txt` 加 `pyserial>=3.5`（同时修好 `pyvisa-py` 的 ASRL 能力，§5.3）——本分支已完成。
- [ ] 评估用锁相 AUX 0–5 V 驱动 CNI 模拟调制口，替代 RS232（§4.4 / §6.3-6）。
- [ ] 若规划脉冲 ODMR：单独立项 AOM 预算（§6.2）。

---

## 9. 参考资料

**Cobolt / HÜBNER Photonics**

1. `pycobolt` 官方库源码（含 `setup.cfg`、LICENSE、`pycobolt/pycobolt.py`）— <https://github.com/cobolt-lasers/pycobolt>
2. `cobolt-lasers/samples`（`python/hello_laser.py`）— <https://github.com/cobolt-lasers/samples>
3. Cobolt 05-01 Series 手册 D0106-R（2025-04）— 命令表、串口参数、USB 驱动、Direct Input、引脚定义
4. Cobolt 05-01 Series 手册（2020-04 版）— 更完整的 `@cobas` / `@cobasdr` OEM 命令说明
5. Cobolt 05-01 Series 数据表 D0350-U（2026-01）— 型号编码、Gen 5b、通讯接口引脚
6. Cobolt Tor XS 手册 D1139-C（2025-08）— USB VID `0x25DC` / PID `0x03F2`
7. HÜBNER Photonics 下载页 — Cobolt Monitor 版本矩阵、USB 驱动、LabVIEW、GitHub 指引 — <https://hubner-photonics.com/downloads/>
8. Micro-Manager `CoboltOfficial` 适配器页 — 支持范围与「一次只能一个程序」 — <https://micro-manager.org/CoboltOfficial>
9. pylablib `Hubner.Cobolt` 源码与文档（`gfv?`/`glm?`/`gsn?`，注明在 06-01 上测试）

**CNI / 长春新产业**

10. `MGL-U series (500-570nm)` 数据表 — 指标、调制选项、电源选项与脚注 3/4
11. `MGL-U-xxx-OEM series` 数据表 — OEM 款指标（DC–30 kHz 调制）
12. `PSU-H-LED` 操作说明（`PDF/PSU-H-LED.pdf`）— **无 RS-232**；TTL±/模拟拨杆、联锁、急停
13. `PSU-III-LCD` 操作说明（`PDF/PSU-III-LCD_manual.pdf`）— RS-232 座、`Menu 3-3 RS-232` 模式、`LINKING...`、TTL/模拟说明
14. CNI 532 nm 高稳定性激光器页 — `MGL-U-532` 300–1500 mW、「高频调制高至 1MHz」选项
15. CNI 激光电源页 — 「集成RS232选项，提供通信协议」
16. CNI 高稳定性激光器（中文）总览页 — 「通过RS232计算机接口与电脑相连来控制激光器的开关光与功率输出」

**本仓库**

17. `backend/app/services/instrument_manager.py` — `pyvisa` / `zhinst` 软依赖与仪器状态模式
18. `backend/app/schemas/instruments.py` — 锁相 AUX 输出、微波 FM 参数
19. `docs/dual_peak_current_tracking_research.md` — 0.2S 频率容限与噪声预算
20. `OFFLINE_SETUP.md` — 离线 wheel 打包流程（决定为何不把 `pycobolt` 写进 `requirements.txt`）
