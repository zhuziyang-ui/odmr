# laser_control — 532 nm 泵浦激光器串口探测工具

配套调研报告：[`docs/laser_python_control_research.md`](../../docs/laser_python_control_research.md)

调研有两处**只能靠真机确认**，这个工具就是为了到货当天把它们一次问清楚：

1. **Cobolt**：Gen 5b 05-01 控制器认不认 `gfv?` / `glm?`。这两条命令不在 05-01 手册的命令表里，但 `pycobolt.CoboltLaser._identify_()` 会在构造时就发它们，一旦收到 `Syntax error: illegal command` 就抛 `RuntimeError("Not a Cobolt laser")` 并关闭串口。
2. **CNI**：波特率、结束符、命令格式全部未公开，需要向 CNI 索取协议文档；在拿到之前只能扫。

## 安全约定

- **Cobolt 探测是只读的**：只发 `sn?`、`l?`、`p?`、`pa?`、`i?`、`glc?`、`ilk?`、`leds?`、`f?`、`hrs?` 和 `gfv?`/`glm?`/`gam?`/`gom?`。**不会**发 `@cob1`、`p`、`slc`、`cp`、`ci` —— 不改变工作点，也不会开光。
- **CNI 扫描会向串口发未知字符串**。运行前请按手册要求把钥匙开关打到 OFF / 关闭快门，并确认前面板已切到 `Menu 3-3 RS-232`（屏幕显示 `RS-232 / LINKING...`）。CLI 会先把这段提示打到 stderr。
- Cobolt 激光器**一次只能被一个程序占用**。跑这个工具时请关掉 Cobolt Monitor™。

## 用法

无硬件自检（离线可跑，CI 也跑这条）：

```bash
python -m scripts.laser_control.probe --simulate cobolt-05-01   # 只实现手册命令 → pycobolt 不可用
python -m scripts.laser_control.probe --simulate cobolt-06-01   # 含 gfv?/glm?    → pycobolt 可用
python -m scripts.laser_control.probe --simulate cni-linking    # 波特率扫描命中 19200
```

有硬件：

```bash
pip install "pyserial>=3.5"

python -m scripts.laser_control.probe --list                         # 列串口（期望 VID 0x25DC / PID 0x03F2）
python -m scripts.laser_control.probe --port COM5 --vendor cobolt    # 能力矩阵 + pycobolt 判定 + 状态快照
python -m scripts.laser_control.probe --port COM7 --vendor cni --scan-baud
python -m scripts.laser_control.probe --port COM7 --vendor cni --baudrate 19200 \
    --probe-string "R" --probe-string "STATUS?"                      # 拿到协议文档后按文档探测
```

## 模块结构

| 文件 | 作用 |
| --- | --- |
| `transport.py` | 字节层（`SerialTransport` / `SimulatedTransport`）+ ASCII 问答层 `LaserLink`。`pyserial` 惰性导入，未安装也能跑模拟器 |
| `cobolt.py` | 05-01 命令表（手册 D0106-R §6.3 原文）、只读探测、`pycobolt` 兼容性判定、`Cobolt0501` 精简驱动 |
| `cni.py` | 波特率 × 结束符 × 探测串扫描，输出原始字节 |
| `simulators.py` | `Cobolt0501Simulator`（只认手册命令）、`Cobolt0601Simulator`（含识别命令）、`CniLinkingSimulator`（仅在指定波特率+RS-232 模式下应答） |
| `probe.py` | CLI |
| `probe_types.py` | `ProbeOutcome` / `ProbeResult` |

## `Cobolt0501` 驱动

`pycobolt` 只有 git 源、没有 PyPI wheel，写进 `requirements.txt` 会打断 `OFFLINE_SETUP.md` 的离线 wheel 流程。`cobolt.py` 里的 `Cobolt0501` 因此提供一个只依赖 `pyserial` 的等价实现，并顺带避开上面的 `gfv?` 握手问题。

注意单位：协议里功率是 **W**、电流是 **A**；`Cobolt0501` 的 API 统一用 **mW / mA**（与 `pycobolt` 一致）。

```python
from scripts.laser_control import LaserLink, SerialTransport
from scripts.laser_control.cobolt import Cobolt0501

with LaserLink(SerialTransport("COM5", 115200)) as link:
    laser = Cobolt0501(link)
    print(laser.snapshot())
    laser.constant_power_mode()
    laser.set_power_mw(200.0)
    laser.turn_on()      # 联锁开路时直接抛错，不做自动重试
```

`turn_on()` 在联锁开路时直接抛 `TransportError`：CDRH 机型（型号末段 `700`）只能靠转钥匙复位，软件层不应该重试。

## 测试

```bash
python -m unittest backend.tests.test_laser_control -v
```
