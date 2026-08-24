# 532 nm 激光器 Python 可控性调研

调研对象：

1. **长春新产业（CNI）MGL-U-532** 二极管泵浦固体激光器
2. **Cobolt（HÜBNER Photonics）0532-05-01-0500-700**（05-01 系列 Samba，532 nm / 500 mW）

调研问题：厂商是否提供官方 Python 控制方式？需要安装什么驱动？如何在本项目（FastAPI 后端）中集成？

## 一、结论速览

| 项目 | Cobolt 0532-05-01-0500-700 | CNI MGL-U-532 |
| --- | --- | --- |
| 官方 Python 库 | **有**：[`pycobolt`](https://github.com/cobolt-lasers/pycobolt)（官方 GitHub 组织维护） | **无**（无公开 SDK，也无官方 GitHub） |
| 官方示例代码 | 有：[cobolt-lasers/samples](https://github.com/cobolt-lasers/samples)（Python + C++） | 无 |
| 数字通信接口 | USB（虚拟串口）或 RS-232，出厂二选一，本型号后缀 `-700` = **USB、CDRH 合规版** | RS-232，**选配**（取决于所配电源型号，下单时需确认） |
| Windows 驱动 | Win10/11 **免驱**（系统自动识别为 USB CDC 串口）；Win8 及更早需装官方 USB 驱动 | 需 CNI 随机提供的 “RS-232 set up file”；物理层用 RS-232 线或 USB 转串口线（装 FTDI/CH340 等转换器驱动） |
| Linux 驱动 | 免驱，内核 `cdc_acm` 识别为 `/dev/ttyACM*`（用户需在 `dialout` 组） | USB 转串口识别为 `/dev/ttyUSB*`，同样免专用驱动 |
| 通信协议 | 公开：ASCII 文本命令，115200 baud、8N1、CR 结尾（手册第 6 章有完整命令表） | 不公开：需向 CNI 索取《RS-232 System interface operation instructions》 |
| 模拟/TTL 调制 | 05-01 系列为 DPSS 恒功率/恒流 CW 光源，不提供直接调制（需外部 AOM） | 选配 TTL / 0–5 V 模拟调制（DC–30 kHz），BNC 输入 |
| Python 集成难度 | 低：`pip install` 后即可用 | 中：需自行用 `pyserial` 封装 CNI 私有协议，或改用 DAQ 模拟电压控制 |

**一句话结论**：Cobolt 有官方 Python 库 `pycobolt`，Windows 10/11 和 Linux 均免驱即插即用；CNI 没有官方 Python SDK，MGL-U-532 只能通过选配的 RS-232 口 + 厂商私有协议自行封装，或通过 TTL/模拟调制口用 DAQ 卡间接控制。

## 二、Cobolt 0532-05-01-0500-700（05-01 Samba 532 nm 500 mW）

### 2.1 型号解读

型号编码 `0532-05-01-0500-700`：

- `0532`：波长 532 nm
- `05-01`：05-01 系列（DPSS，Samba）
- `0500`：额定功率 500 mW
- `700`：**USB 通信、CE/CDRH 合规版**（对照手册：`700 = USB, CE/CDRH Compliant`；`800 = USB, OEM`；RS-232 版本为其他后缀）

即该激光器通过外置控制器上的 mini-USB 数据口通信，枚举为虚拟串口（USB CDC）。

### 2.2 官方 Python 库：pycobolt

- 仓库：<https://github.com/cobolt-lasers/pycobolt>（官方账号 cobolt-lasers 维护，README 明确写 "Official python package for Cobolt Lasers"）
- 手册也直接指引用户使用官方 GitHub 示例：“To get started using a Cobolt laser with a program written C++ or Python, please refer to our example codes at the Hübner Photonics GitHub: https://github.com/cobolt-lasers”
- 要求 **Python ≥ 3.10**，底层依赖 `pyserial`
- 安装：

```bash
python -m pip install git+https://github.com/cobolt-lasers/pycobolt.git
```

（PyPI 上未发布，须从 GitHub 安装。）

### 2.3 pycobolt 对 05-01 的适用性与常用 API

`pycobolt.CoboltLaser` 基类即适用于 05-01 系列（06 系列才会自动切换到 `Cobolt06MLD`/`Cobolt06DPL` 子类）。核心方法：

```python
import pycobolt

# 按 COM 口连接（Windows: "COM5"；Linux: "/dev/ttyACM0"）
laser = pycobolt.CoboltLaser(port="COM5")
# 或按序列号自动扫描: pycobolt.CoboltLaser(serialnumber="12345")

print(laser)                    # 序列号 / 型号 / 波长
laser.turn_on()                 # @cob1: 自动启动序列，含约 60 s 恒流预热
laser.constant_power(500)       # 进入恒功率模式并设 500 mW
laser.set_power(300)            # 改功率 (mW)
laser.get_power()               # 读实际输出功率 (mW)
laser.constant_current()        # 或进入恒流模式
laser.set_current(1500)         # 设电流 (mA)
laser.interlock()               # 联锁状态: 0 关闭 / 1 打开
laser.get_fault(); laser.clear_fault()
laser.turn_off()                # l0
laser.disconnect()
```

辅助函数 `pycobolt.list_lasers()` 可枚举本机所有 Cobolt 激光器。也支持 `with` 上下文管理（退出时自动关光并断开）。

### 2.4 驱动与串口参数

- **Windows 10 / 11**：免驱。插上 USB 后系统自动识别为串口并分配 COM 号（手册原文：“a connected Cobolt laser is automatically detected, and no additional driver installation is necessary”）。
- **Windows 8 及更早**：需从 hubner-photonics.com 下载安装 Cobolt USB 驱动。
- **Linux**：内核 `cdc_acm` 模块自动识别为 `/dev/ttyACM*`；将用户加入 `dialout` 组即可读写。
- **RS-232 版本控制器**（非本型号）：电脑需 RS-232 口或 USB 转 RS-232 转换器。
- 串口参数（pycobolt 已内置）：**115200 baud、8 数据位、1 停止位、无校验；命令以 CR 结尾，应答以 CR+LF 结尾；命令区分大小写**。

### 2.5 使用注意

- 05-01 系列是 DPSS CW 光源，**无直接数字/模拟调制输入**；NV 实验若需要脉冲/开关光，须外接 AOM（这也是 pycobolt 中调制相关方法只出现在 06 系列子类的原因）。
- `turn_on()`（`@cob1`）会执行约 60 s 的恒流预热；指标只在恒功率模式、100% 额定功率下保证。
- **CDRH 版本（-700 正是 CDRH 合规版）**：远程联锁断开后，只能通过钥匙开关重新上电启动，软件 `cf` + `@cob1` 重启仅适用于 OEM 版。
- 官方另提供图形界面 **Cobolt Monitor™**（Windows，需 .NET 4.7.2），可与 Python 调试时交叉验证，但不要与脚本同时占用串口。
- 备选方案：第三方库 [pylablib](https://pylablib.readthedocs.io/) 也内置 Cobolt 驱动；不想引第三方包时按上述串口参数用 `pyserial` 直接发命令即可（协议完全公开在手册第 6 章）。

## 三、CNI MGL-U-532（长春新产业）

### 3.1 官方 Python 支持情况

**没有官方 Python SDK，也没有公开的通信协议文档或官方 GitHub。** 检索结论：

- CNI 官网（cnilaser.com）只提供数据手册和电源（PSU）操作手册 PDF，无任何编程接口下载页。
- 常见开源仪器库（pylablib、qudi-iqo-modules、InstrumentKit 等）均**无** CNI MGL 系列激光器驱动，只能找到个别针对 CNI 光谱仪（DLL + ctypes）的社区项目，与 MGL 激光器无关。
- CNI 部分产品随机附带 Windows 上位机软件和 “RS-232 set up file”，但协议细节需向厂商索取。

### 3.2 可用的三条控制路径

按 MGL-U-532 数据手册与 PSU 手册（以 PSU-III-LCD 为例）整理：

**路径 A：RS-232 数字控制（选配）**

- MGL-U/MGL-F 等系列数据手册明确标注 “Output power adjustable 10–100%; **RS232 control optional**” — RS-232 是**订货时的选配项**，与所配电源型号（PSU-III-LCD、PSU-H、PSU-SR 等）绑定，首先要确认自己这台的 PSU 是否带 RS-232 口。
- 使用前需在 PC 安装随机提供的 “RS-232 set up file”，并在电源面板菜单中把工作模式切换到 **RS-232 working mode**（拨到 Remote 侧），激光器才接受上位机命令。
- 协议（波特率、命令表）不公开，写 Python 前需向 CNI（sales@cnilaser.com）索取《RS-232 System interface operation instructions》。拿到协议后用 `pyserial` 封装即可，典型骨架：

```python
import serial

ser = serial.Serial("COM6", baudrate=9600, bytesize=8,
                    parity=serial.PARITY_NONE, stopbits=1, timeout=1)
ser.write(b"<CNI 协议命令>\r")      # 具体命令字与波特率以 CNI 提供的协议文档为准
print(ser.readline())
```

- 物理层：PSU 背板 RS-232 口 ↔ 电脑串口；无串口的电脑用 USB 转 RS-232 线（需装 FTDI / Prolific / CH340 等芯片驱动，Win10+/Linux 一般自动装好）。

**路径 B：TTL / 模拟调制（选配，推荐用于实验闭环）**

- MGL-U-532 数据手册：“Modulation optional **DC–30 kHz; TTL and Analog modulation optional**”。
- PSU 背板 BNC 输入：Remote 模式下，TTL 版做开关调制；模拟版需 0–5 V 外部电压设定功率（须处于恒流模式）。
- Python 侧不直接和激光器通信，而是驱动 DAQ 卡输出模拟电压/数字电平（如 NI-DAQmx + [`nidaqmx`](https://pypi.org/project/nidaqmx/) 包），这是 NV 实验中最常见、延迟最低的做法，也绕开了 CNI 协议不公开的问题。

**路径 C：面板手动**

- Local 模式下用面板/电位器调功率，不可编程，仅作对照。

### 3.3 使用注意

- PSU-III-LCD 手册注明 RS-232 通信建立有状态约束（须按手册流程在激光器出光前建立通信、在菜单中进入 RS-232 模式），脚本中要处理好模式切换时序。
- 不同批次/不同 PSU 的 CNI 协议并不统一，**拿到自家那台的协议文档之前不要照搬网上的命令字**。
- 若采购时未选配 RS-232 或调制口，则只能手动控制；如需程控建议联系 CNI 补配或换电源。

## 四、对本项目的集成建议

本仓库后端为 FastAPI（`backend/`），依赖中已有 `pyvisa`/`pyvisa-py`。若要把激光器纳入设备管理：

1. **Cobolt**：在 `requirements.txt` 增加 `pyserial`，并从 GitHub 安装 `pycobolt`（或参考其源码自行实现一个 100 行左右的串口封装，避免 git 依赖）；设备发现可用 `serial.tools.list_ports` 按 USB VID/PID 或 `sn?` 应答过滤。
2. **CNI**：先确认 PSU 是否带 RS-232 并向 CNI 索取协议，再写 `pyserial` 封装；若走调制路径，则新增 DAQ（如 `nidaqmx`）依赖，由后端输出 0–5 V 控制功率。
3. 两台激光器都是串口设备，建议与现有微波源（PyVISA）统一抽象为“可发现 + 可连接 + 参数读写”的设备接口，接入 `/device` 页面。

## 五、参考资料

- pycobolt 官方仓库：<https://github.com/cobolt-lasers/pycobolt>
- Cobolt 官方示例（Python/C++）：<https://github.com/cobolt-lasers/samples>
- Cobolt 05-01 系列手册（含串口参数、命令表、型号编码、驱动说明）：<https://hubner-photonics.com/wp-content/uploads/2014/10/D0106-R_Manual-Cobolt-05-01-Series_April_2025.pdf>
- CNI MGL-U-xxx-OEM 系列数据手册（调制/电源选项）：<https://www.cnilaser.com/PDF/MGL-U-xxx-OEM%20Series.pdf>
- CNI PSU-III-LCD 电源操作手册（RS-232 工作模式、TTL/模拟输入）：<https://www.cnilaser.com/PDF/PSU-III-LCD_manual.pdf>
- CNI 532 nm 高稳定性激光器产品页：<http://cnilaser.com/high_stability_laser532.htm>
- pylablib 设备支持列表（含 Cobolt）：<https://pylablib.readthedocs.io/en/stable/devices/devices_basics.html>
