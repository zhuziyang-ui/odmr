"""CNI RS-232 link discovery.

CNI does not publish a Python library or the serial protocol for its laser power
supplies; the parameters (baud rate, terminators, command syntax) come from a
per-unit document that has to be requested from the vendor. Until that document
is in hand, the practical move is to sweep the plausible link parameters and log
whatever bytes come back.

Two documented preconditions gate any reply at all (manual PSU-III-LCD, section
5): the vendor "RS-232 set up file" must be installed, and somebody has to put
the supply into ``Menu 3-3 RS-232`` mode on the front panel so the display shows
``RS-232 / LINKING...``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence

from .transport import LaserLink, Transport, TransportError

CANDIDATE_BAUDRATES: tuple[int, ...] = (9600, 19200, 38400, 57600, 115200)

# (write_termination, read_termination) pairs, most-likely first.
CANDIDATE_TERMINATIONS: tuple[tuple[str, str], ...] = (
    ("\r\n", "\r\n"),
    ("\r", "\r\n"),
    ("\r", "\r"),
    ("\n", "\n"),
)

# Deliberately conservative: query-shaped strings only, nothing that reads like
# a setpoint write. Override via the CLI once the vendor protocol is available.
DEFAULT_PROBE_STRINGS: tuple[str, ...] = ("?", "*IDN?", "VER?")

SAFETY_NOTICE = (
    "CNI 协议未知，扫描会向串口发送未知字符串。请先确认：\n"
    "  1) 钥匙开关 OFF / 快门关闭（手册要求「laser is off」时才通讯）；\n"
    "  2) 前面板已切到 Menu 3-3 RS-232（显示 RS-232 / LINKING...）；\n"
    "  3) 已装厂商的「RS-232 set up file」。"
)


@dataclass
class CniScanHit:
    """One (baudrate, terminator, probe) combination that produced bytes."""

    baudrate: int
    write_termination: str
    read_termination: str
    probe: str
    raw: bytes

    @property
    def hex_bytes(self) -> str:
        return " ".join(f"{byte:02x}" for byte in self.raw)

    @property
    def printable(self) -> str:
        return self.raw.decode("ascii", errors="replace").strip()


@dataclass
class CniScanReport:
    hits: list[CniScanHit] = field(default_factory=list)
    attempted: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def responded(self) -> bool:
        return bool(self.hits)

    def baudrates_with_response(self) -> list[int]:
        return sorted({hit.baudrate for hit in self.hits})

    def summary(self) -> str:
        if not self.attempted:
            return "未执行任何组合。"
        if not self.hits:
            return (
                f"扫了 {self.attempted} 个组合，全部无应答。"
                "先排查：RS-232 模式是否已在前面板选中、电源型号是否真带 RS232 选件、"
                "转换线 TX/RX 是否需要交叉。"
            )
        bauds = ", ".join(str(baud) for baud in self.baudrates_with_response())
        return (
            f"扫了 {self.attempted} 个组合，{len(self.hits)} 个有应答；"
            f"有效波特率候选：{bauds}。请据此向 CNI 核对协议文档。"
        )


def scan_cni_link(
    transport_factory: Callable[[int], Transport],
    *,
    baudrates: Sequence[int] = CANDIDATE_BAUDRATES,
    terminations: Sequence[tuple[str, str]] = CANDIDATE_TERMINATIONS,
    probe_strings: Sequence[str] = DEFAULT_PROBE_STRINGS,
) -> CniScanReport:
    """Sweep link parameters and record every combination that answers.

    ``transport_factory`` is called once per baud rate and must return a fresh
    transport; it is closed before moving to the next baud rate.
    """
    report = CniScanReport()

    for baudrate in baudrates:
        try:
            transport = transport_factory(baudrate)
        except TransportError as err:
            report.errors.append(f"{baudrate} baud: {err}")
            continue

        try:
            for write_termination, read_termination in terminations:
                link = LaserLink(
                    transport,
                    write_termination=write_termination,
                    read_termination=read_termination,
                )
                for probe in probe_strings:
                    report.attempted += 1
                    try:
                        response = link.query(probe)
                    except TransportError as err:
                        report.errors.append(f"{baudrate} baud, probe {probe!r}: {err}")
                        continue
                    if response:
                        report.hits.append(
                            CniScanHit(
                                baudrate=baudrate,
                                write_termination=write_termination,
                                read_termination=read_termination,
                                probe=probe,
                                raw=response.encode("ascii", errors="replace"),
                            )
                        )
        finally:
            transport.close()

    return report
