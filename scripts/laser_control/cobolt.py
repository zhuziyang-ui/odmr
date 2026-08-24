"""Cobolt 05-01 command table, capability probe and a minimal driver.

Command semantics and units are taken verbatim from the Cobolt 05-01 Series
manual (D0106-R, section 6.3). Note the wire units: power is **W** and current
is **A**, while this driver's API speaks mW / mA like ``pycobolt`` does.
"""

from __future__ import annotations

from dataclasses import dataclass

from .probe_types import ProbeOutcome, ProbeResult
from .transport import LaserLink, TransportError

SYNTAX_ERROR_MARKERS = ("syntax error", "illegal command")


@dataclass(frozen=True)
class CommandSpec:
    command: str
    description: str
    documented_for_05_01: bool = True


# Read-only commands. Safe to run on a live system: none of them change the
# operating point or open the shutter.
READ_COMMANDS: tuple[CommandSpec, ...] = (
    CommandSpec("sn?", "序列号 (pycobolt 用于识别)"),
    CommandSpec("l?", "开关光状态 0=OFF 1=ON"),
    CommandSpec("p?", "功率设定值 (W)"),
    CommandSpec("pa?", "内部实测功率 (W)"),
    CommandSpec("i?", "实际驱动电流 (A)"),
    CommandSpec("glc?", "驱动电流设定值 (A)"),
    CommandSpec("ilk?", "联锁状态 0=闭合 1=开路"),
    CommandSpec("leds?", "LED 位图 bit0..3 = POWER/ON/LOCK/ERROR"),
    CommandSpec("f?", "故障码 0/1/3/4"),
    CommandSpec("hrs?", "累计运行小时"),
)

# The two commands ``pycobolt._identify_()`` sends before anything else. They do
# not appear in the 05-01 manual; whether the Gen 5b controller answers them is
# exactly the open question from the research doc.
IDENTIFY_COMMANDS: tuple[CommandSpec, ...] = (
    CommandSpec("gfv?", "固件版本 — pycobolt 的第一条命令", documented_for_05_01=False),
    CommandSpec("glm?", "型号 — pycobolt 用于选择子类", documented_for_05_01=False),
)

# Informational: documented for 06-01, used by pycobolt's get_mode/get_state.
EXTRA_READ_COMMANDS: tuple[CommandSpec, ...] = (
    CommandSpec("gam?", "工作模式 (pycobolt get_mode)", documented_for_05_01=False),
    CommandSpec("gom?", "自启动状态 (pycobolt get_state)", documented_for_05_01=False),
    CommandSpec("@cobas?", "自启动使能状态 (仅 OEM 机型)", documented_for_05_01=False),
    CommandSpec("@cobasdr?", "Direct Input 使能状态 (仅 OEM 机型)", documented_for_05_01=False),
)

# Commands that change the operating point or emit light. Never run implicitly.
EMISSION_COMMANDS: tuple[CommandSpec, ...] = (
    CommandSpec("cp", "进入恒功率模式"),
    CommandSpec("ci", "进入恒流模式"),
    CommandSpec("@cob1", "开光 (走 60 s 预热相)"),
    CommandSpec("l0", "关光"),
)


def classify_response(response: str) -> ProbeOutcome:
    """Map a raw reply onto a probe outcome."""
    if not response:
        return ProbeOutcome.NO_RESPONSE
    lowered = response.lower()
    if any(marker in lowered for marker in SYNTAX_ERROR_MARKERS):
        return ProbeOutcome.SYNTAX_ERROR
    return ProbeOutcome.SUPPORTED


def probe_commands(link: LaserLink, specs: tuple[CommandSpec, ...]) -> list[ProbeResult]:
    """Query each spec once and classify the reply."""
    results: list[ProbeResult] = []
    for spec in specs:
        try:
            response = link.query(spec.command)
        except TransportError as err:
            results.append(
                ProbeResult(
                    command=spec.command,
                    description=spec.description,
                    outcome=ProbeOutcome.LINK_ERROR,
                    detail=str(err),
                )
            )
            continue
        results.append(
            ProbeResult(
                command=spec.command,
                description=spec.description,
                outcome=classify_response(response),
                response=response,
            )
        )
    return results


def probe_cobolt(link: LaserLink, *, include_extra: bool = True) -> list[ProbeResult]:
    """Run the read-only Cobolt capability probe.

    Emission-affecting commands are deliberately excluded; the caller has to run
    them explicitly with the laser interlock and shutter under human control.
    """
    specs = IDENTIFY_COMMANDS + READ_COMMANDS
    if include_extra:
        specs = specs + EXTRA_READ_COMMANDS
    return probe_commands(link, specs)


def assess_pycobolt_compatibility(results: list[ProbeResult]) -> tuple[bool, str]:
    """Decide whether ``pycobolt.CoboltLaser`` can connect, and explain why.

    ``pycobolt._identify_()`` aborts with ``RuntimeError("Not a Cobolt laser")``
    when ``gfv?`` answers with anything containing "error". It then reads
    ``glm?`` into ``modelnumber``; leaving that ``None`` makes ``set_current()``
    raise ``TypeError`` later on.
    """
    by_command = {result.command: result for result in results}
    gfv = by_command.get("gfv?")
    glm = by_command.get("glm?")

    if gfv is None:
        return False, "未探测 gfv?，无法判定。"

    if gfv.outcome is ProbeOutcome.SYNTAX_ERROR:
        return False, (
            "gfv? 返回语法错误 → pycobolt._identify_() 会抛 "
            'RuntimeError("Not a Cobolt laser") 并关闭串口。'
            "请改用本模块的 Cobolt0501 驱动，或内联修改 pycobolt 的 _identify_()。"
        )
    if gfv.outcome is ProbeOutcome.NO_RESPONSE:
        return False, (
            "gfv? 无应答 → pycobolt 的 readline 超时会抛 "
            'RuntimeError("Syntax Error: No response on gfv?")。'
            "请确认波特率 115200、结束符 CR，以及控制器已上电。"
        )
    if gfv.outcome is ProbeOutcome.LINK_ERROR:
        return False, f"链路错误，无法判定：{gfv.detail}"

    if glm is None or not glm.supported:
        return False, (
            f"gfv? 通过（{gfv.response}）但 glm? 未通过 → modelnumber 会是 None，"
            "后续 set_current() 会抛 TypeError。建议自写驱动或显式传 modelnumber。"
        )

    return True, (
        f"gfv? = {gfv.response}，glm? = {glm.response} → pycobolt 可直接连接，"
        "05-01 会保留在基类 CoboltLaser（命令集与单位换算均匹配）。"
    )


class Cobolt0501:
    """Minimal Cobolt 05-01 driver: the ~150 lines the research doc recommends.

    Exists so the project can avoid a git-only dependency that would break the
    offline wheel bundle (see ``OFFLINE_SETUP.md``). API units are mW / mA;
    the wire protocol uses W / A.
    """

    def __init__(self, link: LaserLink) -> None:
        self.link = link

    def _query(self, command: str) -> str:
        response = self.link.query(command)
        outcome = classify_response(response)
        if outcome is ProbeOutcome.SYNTAX_ERROR:
            raise TransportError(f"laser rejected {command!r}: {response}")
        if outcome is ProbeOutcome.NO_RESPONSE:
            raise TransportError(f"no response to {command!r}")
        return response

    # -- identity / health ----------------------------------------------
    def serial_number(self) -> str:
        return self._query("sn?")

    def operating_hours(self) -> float:
        return float(self._query("hrs?"))

    def is_on(self) -> bool:
        return self._query("l?") == "1"

    def interlock_open(self) -> bool:
        return self._query("ilk?") == "1"

    def fault_code(self) -> int:
        return int(self._query("f?"))

    def led_bits(self) -> dict[str, bool]:
        bits = int(self._query("leds?"))
        return {
            "power_on": bool(bits & 0b0001),
            "laser_on": bool(bits & 0b0010),
            "laser_lock": bool(bits & 0b0100),
            "error": bool(bits & 0b1000),
        }

    # -- readback --------------------------------------------------------
    def measured_power_mw(self) -> float:
        return float(self._query("pa?")) * 1000.0

    def power_setpoint_mw(self) -> float:
        return float(self._query("p?")) * 1000.0

    def measured_current_ma(self) -> float:
        return float(self._query("i?")) * 1000.0

    def current_setpoint_ma(self) -> float:
        return float(self._query("glc?")) * 1000.0

    # -- control ---------------------------------------------------------
    def set_power_mw(self, power_mw: float) -> None:
        self._query(f"p {power_mw / 1000.0:.6f}")

    def set_current_ma(self, current_ma: float) -> None:
        self._query(f"slc {current_ma / 1000.0:.6f}")

    def constant_power_mode(self) -> None:
        self._query("cp")

    def constant_current_mode(self) -> None:
        self._query("ci")

    def turn_on(self) -> None:
        """Start the laser via the fixed ~60 s warm-up phase.

        On a CDRH unit (config code 700) the key switch must already be ON and
        the interlock loop closed; there is no software substitute.
        """
        if self.interlock_open():
            raise TransportError(
                "interlock is open; a CDRH unit can only be restarted with the key switch"
            )
        self._query("@cob1")

    def turn_off(self) -> None:
        self._query("l0")

    def clear_fault(self) -> None:
        self._query("cf")

    def snapshot(self) -> dict[str, object]:
        """One consistent read of everything that is safe to poll."""
        return {
            "serial_number": self.serial_number(),
            "on": self.is_on(),
            "interlock_open": self.interlock_open(),
            "fault_code": self.fault_code(),
            "leds": self.led_bits(),
            "power_setpoint_mw": self.power_setpoint_mw(),
            "measured_power_mw": self.measured_power_mw(),
            "current_setpoint_ma": self.current_setpoint_ma(),
            "measured_current_ma": self.measured_current_ma(),
            "operating_hours": self.operating_hours(),
        }
