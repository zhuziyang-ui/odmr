"""CLI for probing 532 nm pump-laser serial links.

Run from the repo root:

    python -m scripts.laser_control.probe --simulate cobolt-05-01
    python -m scripts.laser_control.probe --list
    python -m scripts.laser_control.probe --port COM5 --vendor cobolt
    python -m scripts.laser_control.probe --port COM7 --vendor cni --scan-baud

The Cobolt probe is read-only: it never sends ``@cob1``, ``p``, ``slc``, ``cp``
or ``ci``, so it cannot change the operating point or start emission.
"""

from __future__ import annotations

import argparse
import sys

from .cni import (
    CANDIDATE_BAUDRATES,
    DEFAULT_PROBE_STRINGS,
    SAFETY_NOTICE,
    CniScanReport,
    scan_cni_link,
)
from .cobolt import (
    Cobolt0501,
    assess_pycobolt_compatibility,
    probe_cobolt,
)
from .probe_types import ProbeResult
from .simulators import (
    CniLinkingSimulator,
    Cobolt0501Simulator,
    Cobolt0601Simulator,
)
from .transport import LaserLink, SerialTransport, SimulatedTransport, TransportError

SIMULATION_TARGETS = ("cobolt-05-01", "cobolt-06-01", "cni-linking")

_RULE = "-" * 78


def _print_header(title: str) -> None:
    print()
    print(title)
    print(_RULE)


def format_probe_table(results: list[ProbeResult]) -> str:
    """Render the capability matrix."""
    lines = [f"{'':4s} {'命令':<12s} {'应答':<26s} 说明", _RULE]
    for result in results:
        response = result.response or result.detail or "(无应答)"
        if len(response) > 25:
            response = response[:22] + "..."
        lines.append(
            f"{result.outcome.marker} {result.command:<12s} {response:<26s} {result.description}"
        )
    lines.append(_RULE)
    lines.append("OK = 有效应答   SYN = 语法错误   ---- = 无应答   ERR = 链路错误")
    return "\n".join(lines)


def list_serial_ports() -> int:
    try:
        from serial.tools import list_ports
    except ImportError:
        print("未安装 pyserial。请先执行: pip install pyserial>=3.5", file=sys.stderr)
        return 2

    ports = list(list_ports.comports())
    if not ports:
        print("未发现任何串口。")
        return 0

    _print_header("可用串口")
    for port in ports:
        print(f"  {port.device:<16s} {port.description}")
        print(f"  {'':16s} hwid={port.hwid}")
    print()
    print("Cobolt USB 数据口的期望标识：VID 0x25DC / PID 0x03F2（含序列号）。")
    return 0


def run_cobolt_probe(link: LaserLink, *, label: str, read_snapshot: bool) -> int:
    _print_header(f"Cobolt 05-01 能力矩阵 — {label}")
    results = probe_cobolt(link)
    print(format_probe_table(results))

    compatible, verdict = assess_pycobolt_compatibility(results)
    _print_header("pycobolt 兼容性判定")
    print(f"结论: {'可直接使用' if compatible else '不能直接使用'}")
    print(f"依据: {verdict}")

    if read_snapshot:
        _print_header("只读状态快照")
        try:
            for key, value in Cobolt0501(link).snapshot().items():
                print(f"  {key:<22s} {value}")
        except TransportError as err:
            print(f"  读取失败: {err}")

    return 0


def run_cni_scan(report: CniScanReport, *, label: str) -> int:
    _print_header(f"CNI RS-232 链路扫描 — {label}")
    if not report.hits:
        print("无任何应答。")
    else:
        print(f"{'波特率':>8s}  {'写/读结束符':<16s} {'探测串':<8s} 原始应答")
        print(_RULE)
        for hit in report.hits:
            terminators = f"{hit.write_termination!r}/{hit.read_termination!r}"
            print(
                f"{hit.baudrate:>8d}  {terminators:<16s} {hit.probe:<8s} "
                f"{hit.printable}  [{hit.hex_bytes}]"
            )
        print(_RULE)

    print()
    print(f"小结: {report.summary()}")
    if report.errors:
        print()
        print("链路错误:")
        for error in report.errors[:10]:
            print(f"  - {error}")
    return 0


def run_simulation(target: str) -> int:
    if target == "cobolt-05-01":
        simulator = Cobolt0501Simulator()
        with LaserLink(SimulatedTransport(simulator)) as link:
            return run_cobolt_probe(
                link,
                label=f"模拟器 {simulator.model}（仅实现手册记载命令）",
                read_snapshot=True,
            )

    if target == "cobolt-06-01":
        simulator = Cobolt0601Simulator()
        with LaserLink(SimulatedTransport(simulator)) as link:
            return run_cobolt_probe(
                link,
                label=f"模拟器 {simulator.model}（含 gfv?/glm? 识别命令）",
                read_snapshot=True,
            )

    if target == "cni-linking":
        device = CniLinkingSimulator(baudrate=19200)
        report = scan_cni_link(
            lambda baudrate: SimulatedTransport(
                device.responder_for(baudrate), baudrate=baudrate
            )
        )
        return run_cni_scan(report, label="模拟器（真实波特率 19200，已进入 RS-232 模式）")

    print(f"未知模拟目标: {target}", file=sys.stderr)
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.laser_control.probe",
        description="探测 532 nm 泵浦激光器串口链路（Cobolt 05-01 / CNI RS-232）。",
    )
    parser.add_argument("--list", action="store_true", help="列出本机串口后退出")
    parser.add_argument(
        "--simulate",
        choices=SIMULATION_TARGETS,
        help="对内置模拟器运行（无需硬件，用于离线自检）",
    )
    parser.add_argument("--port", help="串口设备，如 COM5 或 /dev/ttyUSB0")
    parser.add_argument(
        "--vendor",
        choices=("cobolt", "cni"),
        help="厂商：cobolt = 05-01 能力矩阵，cni = 链路参数扫描",
    )
    parser.add_argument(
        "--baudrate",
        type=int,
        default=115200,
        help="Cobolt 固定 115200（默认）；CNI 未知",
    )
    parser.add_argument("--timeout", type=float, default=1.0, help="读超时（秒）")
    parser.add_argument(
        "--scan-baud",
        action="store_true",
        help="CNI：扫描候选波特率与结束符组合",
    )
    parser.add_argument(
        "--probe-string",
        action="append",
        default=None,
        help="CNI：自定义探测串（可重复）",
    )
    parser.add_argument(
        "--no-snapshot",
        action="store_true",
        help="Cobolt：跳过只读状态快照",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list:
        return list_serial_ports()

    if args.simulate:
        return run_simulation(args.simulate)

    if not args.port or not args.vendor:
        parser.error("硬件模式需要同时给出 --port 与 --vendor（或改用 --simulate / --list）")

    if args.vendor == "cobolt":
        try:
            transport = SerialTransport(args.port, args.baudrate, timeout_s=args.timeout)
        except TransportError as err:
            print(f"打开串口失败: {err}", file=sys.stderr)
            return 1
        with LaserLink(transport) as link:
            return run_cobolt_probe(
                link,
                label=f"{args.port} @ {args.baudrate}",
                read_snapshot=not args.no_snapshot,
            )

    print(SAFETY_NOTICE, file=sys.stderr)
    probe_strings = tuple(args.probe_string or DEFAULT_PROBE_STRINGS)
    baudrates = CANDIDATE_BAUDRATES if args.scan_baud else (args.baudrate,)
    report = scan_cni_link(
        lambda baudrate: SerialTransport(args.port, baudrate, timeout_s=args.timeout),
        baudrates=baudrates,
        probe_strings=probe_strings,
    )
    return run_cni_scan(report, label=f"{args.port}")


if __name__ == "__main__":
    raise SystemExit(main())
