"""Device simulators used to validate the probe without hardware.

Two Cobolt variants exist on purpose: they bracket the open question from the
research doc. ``Cobolt0501Simulator`` implements exactly the command table
printed in the 05-01 manual and rejects everything else, which is the pessimistic
case where ``pycobolt`` cannot connect. ``Cobolt0601Simulator`` additionally
answers the ``gfv?`` / ``glm?`` identification commands, i.e. the case where
``pycobolt`` works out of the box.
"""

from __future__ import annotations

SYNTAX_ERROR = "Syntax error: illegal command"


class Cobolt0501Simulator:
    """Cobolt 05-01 Gen 5b controller, CDRH configuration.

    Implements the documented command set only. OEM-only commands (``l1``,
    ``@cobas``, ``@cobasdr``) are rejected the way a CDRH unit does, and the
    identification commands ``gfv?`` / ``glm?`` are absent from the manual.
    """

    model = "0532-05-01-0500-700"

    def __init__(
        self,
        *,
        serial_number: str = "112233",
        nominal_power_w: float = 0.5,
        interlock_open: bool = False,
    ) -> None:
        self.serial_number = serial_number
        self.nominal_power_w = nominal_power_w
        self.interlock_open = interlock_open
        self.on = False
        self.power_setpoint_w = nominal_power_w
        self.current_setpoint_a = 1.85
        self.constant_power_mode = True
        self.fault = 3 if interlock_open else 0
        self.operating_hours = 421.5

    # -- helpers ---------------------------------------------------------
    def _measured_power_w(self) -> float:
        if not self.on or self.interlock_open:
            return 0.0
        return self.power_setpoint_w if self.constant_power_mode else self.power_setpoint_w * 0.98

    def _measured_current_a(self) -> float:
        if not self.on or self.interlock_open:
            return 0.0
        return self.current_setpoint_a

    def _leds(self) -> int:
        bits = 1  # POWER ON
        if self.on:
            bits |= 1 << 1  # LASER ON
            bits |= 1 << 2  # LASER LOCK
        if self.fault:
            bits |= 1 << 3  # ERROR
        return bits

    # -- protocol --------------------------------------------------------
    def __call__(self, command: str) -> str | None:
        if not command:
            return None
        head, _, argument = command.partition(" ")
        argument = argument.strip()

        if command == "?":
            return "OK"
        if command == "l?":
            return "1" if self.on else "0"
        if command == "@cob1":
            if self.interlock_open:
                self.fault = 3
                return "OK"
            self.on = True
            self.fault = 0
            return "OK"
        if command == "l0":
            self.on = False
            return "OK"
        if command == "p?":
            return f"{self.power_setpoint_w:.4f}"
        if head == "p" and argument:
            self.power_setpoint_w = min(float(argument), self.nominal_power_w)
            return "OK"
        if command == "pa?":
            return f"{self._measured_power_w():.4f}"
        if command == "i?":
            return f"{self._measured_current_a():.4f}"
        if command == "glc?":
            return f"{self.current_setpoint_a:.4f}"
        if head == "slc" and argument:
            self.current_setpoint_a = float(argument)
            return "OK"
        if command == "cp":
            self.constant_power_mode = True
            return "OK"
        if command == "ci":
            self.constant_power_mode = False
            return "OK"
        if command == "ilk?":
            return "1" if self.interlock_open else "0"
        if command == "leds?":
            return str(self._leds())
        if command == "f?":
            return str(self.fault)
        if command == "cf":
            # A CDRH unit still refuses to clear while the loop is open.
            self.fault = 3 if self.interlock_open else 0
            return "OK"
        if command == "sn?":
            return self.serial_number
        if command == "hrs?":
            return f"{self.operating_hours:.1f}"

        # OEM-only and 06-01-era commands are not available here.
        return SYNTAX_ERROR


class Cobolt0601Simulator(Cobolt0501Simulator):
    """Same base protocol plus the identification commands ``pycobolt`` needs."""

    model = "0532-06-01-0500-100"

    def __init__(self, *, firmware: str = "1.4.2", **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.firmware = firmware

    def __call__(self, command: str) -> str | None:
        if command == "gfv?":
            return self.firmware
        if command == "glm?":
            return self.model
        if command == "gsn?":
            return self.serial_number
        if command == "gam?":
            return "1" if self.constant_power_mode else "0"
        if command == "gom?":
            return "2" if self.on else "0"
        return super().__call__(command)


class CniLinkingSimulator:
    """Stand-in for a CNI PSU whose RS-232 protocol is undocumented.

    Two behaviours matter for the probe: the unit is silent at the wrong baud
    rate, and it is silent until the front panel has been switched into
    ``Menu 3-3 RS-232`` mode (manual PSU-III-LCD, section 5).
    """

    def __init__(
        self,
        *,
        baudrate: int = 9600,
        rs232_mode_selected: bool = True,
        echo_prefix: str = "CNI",
    ) -> None:
        self.baudrate = baudrate
        self.rs232_mode_selected = rs232_mode_selected
        self.echo_prefix = echo_prefix
        self.observed: list[str] = []

    def responder_for(self, baudrate: int):
        """Build a responder bound to ``baudrate`` (silent when mismatched)."""

        def _respond(command: str) -> str | None:
            self.observed.append(f"{baudrate}:{command}")
            if baudrate != self.baudrate or not self.rs232_mode_selected:
                return None
            if not command:
                return None
            return f"{self.echo_prefix}:{command}:OK"

        return _respond
