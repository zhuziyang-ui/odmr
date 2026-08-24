"""Cobolt 05-01 (Samba) serial control using the official ASCII protocol.

The official ``pycobolt`` package is optional. This module speaks the same
115200 8N1 / CR protocol documented for Cobolt 05-01, so it works without
that dependency. A built-in simulator lets CI and local UI work without a
laser attached.

Target model for this repo: ``0532-05-01-0500-700``
(532 nm / 500 mW / USB / CE+CDRH).
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # pragma: no cover
    serial = None
    list_ports = None

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "0532-05-01-0500-700"
DEFAULT_BAUDRATE = 115200
DEFAULT_TIMEOUT_S = 1.0
COMMAND_GAP_S = 0.10
SIM_PORT = "SIM"

FAULT_LABELS = {
    0: "no_fault",
    1: "temperature_error",
    3: "open_interlock",
    4: "constant_power_fault",
}


class CoboltTransport(Protocol):
    def query(self, command: str, timeout_s: float | None = None) -> str: ...
    def close(self) -> None: ...


def parse_model_number(model: str) -> dict[str, Any]:
    parts = [item.strip() for item in str(model or "").split("-") if item.strip()]
    wavelength_nm = 532
    nominal_power_mw = 500
    config_code = "700"
    series = "05-01"
    if parts:
        try:
            wavelength_nm = int(parts[0])
        except ValueError:
            wavelength_nm = 532
    if len(parts) >= 4:
        try:
            nominal_power_mw = int(parts[3])
        except ValueError:
            nominal_power_mw = 500
    if len(parts) >= 5:
        config_code = parts[4]
    if len(parts) >= 3:
        series = f"{parts[1]}-{parts[2]}"
    config_map = {
        "500": {"link": "rs232", "compliance": "cdrh"},
        "600": {"link": "rs232", "compliance": "oem"},
        "700": {"link": "usb", "compliance": "cdrh"},
        "800": {"link": "usb", "compliance": "oem"},
    }
    extra = config_map.get(config_code, {"link": "unknown", "compliance": "unknown"})
    return {
        "model": model or DEFAULT_MODEL,
        "wavelength_nm": wavelength_nm,
        "series": series,
        "nominal_power_mw": nominal_power_mw,
        "config_code": config_code,
        "link": extra["link"],
        "compliance": extra["compliance"],
        "product": "Cobolt Samba" if wavelength_nm == 532 else "Cobolt 05-01",
    }


def decode_leds(value: int) -> dict[str, bool]:
    bits = int(value)
    return {
        "power": bool(bits & 0x01),
        "laser_on": bool(bits & 0x02),
        "laser_lock": bool(bits & 0x04),
        "error": bool(bits & 0x08),
        "raw": bits,
    }


class CoboltLaserError(RuntimeError):
    """Raised for protocol, safety, or transport failures."""


class SimulatedCoboltTransport:
    """In-memory 05-01 command handler for offline development and tests."""

    def __init__(
        self,
        *,
        serial_number: str = "SIM-SAMBA-0500",
        model: str = DEFAULT_MODEL,
        firmware: str = "5b-sim",
    ) -> None:
        self.serial_number = serial_number
        self.model = model
        self.firmware = firmware
        self.emission_on = False
        self.mode = "cp"
        self.power_setpoint_w = 0.080
        self.current_setpoint_a = 0.35
        self.interlock_open = False
        self.key_on = True
        self.fault = 0
        self.hours = 12.5
        self.closed = False

    def close(self) -> None:
        self.closed = True

    def query(self, command: str, timeout_s: float | None = None) -> str:
        del timeout_s
        if self.closed:
            raise CoboltLaserError("模拟激光器已关闭。")
        message = (command or "").strip()
        if not message:
            raise CoboltLaserError("空命令。")
        if message == "?":
            return "OK"
        if message == "sn?":
            return self.serial_number
        if message == "glm?":
            return self.model
        if message == "gfv?":
            return self.firmware
        if message == "hrs?":
            return f"{self.hours:.1f}"
        if message == "l?":
            return "1" if self.emission_on else "0"
        if message == "@cob1":
            if self.interlock_open:
                self.fault = 3
                self.emission_on = False
                return "OK"
            if not self.key_on:
                return "OK"
            self.emission_on = True
            self.fault = 0
            return "OK"
        if message == "l0":
            self.emission_on = False
            return "OK"
        if message == "p?":
            return f"{self.power_setpoint_w:.6f}"
        if message.startswith("p "):
            self.power_setpoint_w = float(message.split(None, 1)[1])
            return "OK"
        if message == "pa?":
            if not self.emission_on:
                return "0.000000"
            return f"{self.power_setpoint_w:.6f}"
        if message == "i?":
            if not self.emission_on:
                return "0.000000"
            if self.mode == "ci":
                return f"{self.current_setpoint_a:.6f}"
            return "0.420000"
        if message == "glc?":
            return f"{self.current_setpoint_a:.6f}"
        if message.startswith("slc "):
            self.current_setpoint_a = float(message.split(None, 1)[1])
            return "OK"
        if message == "cp":
            self.mode = "cp"
            return "OK"
        if message == "ci":
            self.mode = "ci"
            return "OK"
        if message == "ilk?":
            return "1" if self.interlock_open else "0"
        if message == "leds?":
            bits = 1
            if self.emission_on:
                bits |= 2
                bits |= 4
            if self.fault:
                bits |= 8
            return str(bits)
        if message == "f?":
            return str(self.fault)
        if message == "cf":
            if not self.interlock_open:
                self.fault = 0
            return "OK"
        if message == "gam?":
            return "1" if self.mode == "cp" else "0"
        if message == "gom?":
            if self.fault:
                return "5"
            if self.emission_on:
                return "2"
            return "1" if self.key_on else "0"
        raise CoboltLaserError(f"Syntax error: illegal command ({message})")


class SerialCoboltTransport:
    def __init__(
        self,
        port: str,
        *,
        baudrate: int = DEFAULT_BAUDRATE,
        timeout_s: float = DEFAULT_TIMEOUT_S,
    ) -> None:
        if serial is None:
            raise CoboltLaserError("未安装 pyserial，无法打开串口。请先 pip install pyserial。")
        self._lock = threading.Lock()
        self._last_send = 0.0
        try:
            self._port = serial.Serial(
                port=port,
                baudrate=baudrate,
                bytesize=8,
                parity="N",
                stopbits=1,
                timeout=timeout_s,
                write_timeout=timeout_s,
            )
        except Exception as exc:  # pragma: no cover - depends on host serial
            raise CoboltLaserError(f"无法打开串口 {port}: {exc}") from exc

    def close(self) -> None:
        try:
            self._port.close()
        except Exception:
            pass

    def query(self, command: str, timeout_s: float | None = None) -> str:
        payload = command.strip() + "\r"
        with self._lock:
            gap = COMMAND_GAP_S - (time.perf_counter() - self._last_send)
            if gap > 0:
                time.sleep(gap)
            original_timeout = self._port.timeout
            try:
                if timeout_s is not None:
                    self._port.timeout = timeout_s
                self._port.reset_input_buffer()
                self._port.write(payload.encode("ascii"))
                raw = self._port.readline()
                self._last_send = time.perf_counter()
            except Exception as exc:
                raise CoboltLaserError(f"串口读写失败 ({command}): {exc}") from exc
            finally:
                self._port.timeout = original_timeout
        text = raw.decode("ascii", errors="replace").strip()
        if not text:
            raise CoboltLaserError(f"激光器对命令 {command!r} 没有应答。")
        if text.lower().startswith("syntax error"):
            raise CoboltLaserError(text)
        return text


@dataclass
class CoboltStatus:
    connected: bool
    simulate: bool
    port: str
    serial_number: str
    model: str
    firmware: str
    product: str
    wavelength_nm: int
    emission_on: bool
    mode: str
    power_setpoint_mw: float
    measured_power_mw: float
    current_a: float
    current_setpoint_a: float
    interlock_open: bool
    fault: int
    fault_label: str
    hours: float
    leds: dict[str, Any]
    max_power_mw: float
    last_error: str = ""
    model_info: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "connected": self.connected,
            "simulate": self.simulate,
            "port": self.port,
            "serial_number": self.serial_number,
            "model": self.model,
            "firmware": self.firmware,
            "product": self.product,
            "wavelength_nm": self.wavelength_nm,
            "emission_on": self.emission_on,
            "mode": self.mode,
            "power_setpoint_mw": self.power_setpoint_mw,
            "measured_power_mw": self.measured_power_mw,
            "current_a": self.current_a,
            "current_setpoint_a": self.current_setpoint_a,
            "interlock_open": self.interlock_open,
            "fault": self.fault,
            "fault_label": self.fault_label,
            "hours": self.hours,
            "leds": self.leds,
            "max_power_mw": self.max_power_mw,
            "last_error": self.last_error,
            "model_info": self.model_info,
        }


class CoboltLaserController:
    """High-level Python control for one Cobolt 05-01 laser."""

    def __init__(
        self,
        *,
        default_model: str = DEFAULT_MODEL,
        max_power_mw: float | None = None,
    ) -> None:
        info = parse_model_number(default_model)
        self.default_model = default_model
        self.max_power_mw = float(max_power_mw or info["nominal_power_mw"])
        self._transport: CoboltTransport | None = None
        self.simulate = False
        self.port = ""
        self.last_error = ""
        self._lock = threading.RLock()

    @staticmethod
    def discover() -> list[dict[str, str]]:
        ports = [
            {
                "port": SIM_PORT,
                "label": f"模拟 {DEFAULT_MODEL}",
                "hwid": "SIM",
                "serial_number": "SIM-SAMBA-0500",
            }
        ]
        if list_ports is None:
            return ports
        for item in list_ports.comports():
            ports.append(
                {
                    "port": item.device,
                    "label": item.description or item.device,
                    "hwid": getattr(item, "hwid", "") or "",
                    "serial_number": getattr(item, "serial_number", "") or "",
                }
            )
        return ports

    @property
    def connected(self) -> bool:
        return self._transport is not None

    def connect(
        self,
        *,
        port: str = SIM_PORT,
        simulate: bool | None = None,
        baudrate: int = DEFAULT_BAUDRATE,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        serial_number: str = "",
        max_power_mw: float | None = None,
        model: str = "",
    ) -> CoboltStatus:
        with self._lock:
            self.disconnect(turn_off=False)
            use_sim = SIM_PORT.upper() == str(port).upper() if simulate is None else bool(simulate)
            if use_sim:
                transport: CoboltTransport = SimulatedCoboltTransport(
                    model=model or self.default_model,
                )
            else:
                transport = SerialCoboltTransport(port, baudrate=baudrate, timeout_s=timeout_s)
            self._transport = transport
            self.simulate = use_sim
            self.port = port if not use_sim else SIM_PORT
            if max_power_mw is not None:
                self.max_power_mw = float(max_power_mw)
            try:
                ping = self._query("?")
                if ping != "OK":
                    raise CoboltLaserError(f"设备应答异常: {ping}")
                firmware = self._query("gfv?")
                if "error" in firmware.lower():
                    raise CoboltLaserError("目标不是 Cobolt 激光器。")
                if serial_number:
                    reported = self._query("sn?")
                    if reported != serial_number:
                        raise CoboltLaserError(
                            f"序列号不匹配：期望 {serial_number}，实际 {reported}。"
                        )
            except Exception:
                self.disconnect(turn_off=False)
                raise
            self.last_error = ""
            return self.status()

    def disconnect(self, *, turn_off: bool = True) -> None:
        with self._lock:
            transport = self._transport
            if transport is None:
                return
            if turn_off:
                try:
                    transport.query("l0")
                except Exception as exc:
                    logger.warning("disconnect turn-off failed: %s", exc)
            try:
                transport.close()
            except Exception:
                pass
            self._transport = None
            self.port = ""
            self.simulate = False

    def _require(self) -> CoboltTransport:
        if self._transport is None:
            raise CoboltLaserError("激光器未连接。")
        return self._transport

    def _query(self, command: str) -> str:
        return self._require().query(command)

    def _to_float(self, command: str) -> float:
        text = self._query(command)
        try:
            return float(text)
        except ValueError as exc:
            raise CoboltLaserError(f"无法解析 {command} 的返回值 {text!r}") from exc

    def _to_int(self, command: str) -> int:
        text = self._query(command)
        try:
            return int(float(text))
        except ValueError as exc:
            raise CoboltLaserError(f"无法解析 {command} 的返回值 {text!r}") from exc

    def interlock_open(self) -> bool:
        return self._to_int("ilk?") == 1

    def get_fault(self) -> int:
        return self._to_int("f?")

    def clear_fault(self) -> str:
        return self._query("cf")

    def is_on(self) -> bool:
        return self._query("l?") == "1"

    def turn_off(self) -> CoboltStatus:
        with self._lock:
            self._query("l0")
            return self.status()

    def turn_on(self) -> CoboltStatus:
        with self._lock:
            if self.interlock_open():
                raise CoboltLaserError("联锁断开，禁止出光。请接好联锁后再开激光。")
            fault = self.get_fault()
            if fault:
                raise CoboltLaserError(
                    f"存在故障 {fault} ({FAULT_LABELS.get(fault, 'unknown')})，请先清除故障。"
                    "CDRH 机型在联锁复位后还需要拨一次钥匙。"
                )
            self._query("@cob1")
            return self.status()

    def set_power_mw(self, power_mw: float) -> CoboltStatus:
        with self._lock:
            value = float(power_mw)
            if not (0.0 <= value <= self.max_power_mw + 1e-9):
                raise CoboltLaserError(
                    f"功率 {value:.3f} mW 超出上限 {self.max_power_mw:.1f} mW。"
                )
            self._query(f"p {value / 1000.0:.6f}")
            return self.status()

    def set_current_a(self, current_a: float) -> CoboltStatus:
        with self._lock:
            value = float(current_a)
            if value < 0:
                raise CoboltLaserError("电流不能为负。")
            self._query(f"slc {value:.6f}")
            return self.status()

    def set_mode(self, mode: str) -> CoboltStatus:
        with self._lock:
            key = str(mode).strip().lower()
            if key in {"cp", "constant_power", "power"}:
                self._query("cp")
            elif key in {"ci", "constant_current", "current"}:
                self._query("ci")
            else:
                raise CoboltLaserError(f"不支持的工作模式: {mode}")
            return self.status()

    def apply(
        self,
        *,
        emission_on: bool | None = None,
        power_mw: float | None = None,
        mode: str | None = None,
        current_a: float | None = None,
        clear_fault: bool = False,
    ) -> CoboltStatus:
        with self._lock:
            if clear_fault:
                self.clear_fault()
            if mode is not None:
                self.set_mode(mode)
            if power_mw is not None:
                self.set_power_mw(power_mw)
            if current_a is not None:
                self.set_current_a(current_a)
            if emission_on is True:
                self.turn_on()
            elif emission_on is False:
                self.turn_off()
            return self.status()

    def status(self) -> CoboltStatus:
        self._require()
        model = self._safe_query("glm?", self.default_model)
        info = parse_model_number(model)
        emission = self._safe_query("l?", "0") == "1"
        mode_code = self._safe_query("gam?", "1")
        fault = 0
        try:
            fault = int(float(self._safe_query("f?", "0")))
        except ValueError:
            fault = 0
        leds_raw = 0
        try:
            leds_raw = int(float(self._safe_query("leds?", "1")))
        except ValueError:
            leds_raw = 1
        return CoboltStatus(
            connected=True,
            simulate=self.simulate,
            port=self.port,
            serial_number=self._safe_query("sn?", ""),
            model=model,
            firmware=self._safe_query("gfv?", ""),
            product=str(info["product"]),
            wavelength_nm=int(info["wavelength_nm"]),
            emission_on=emission,
            mode="constant_power" if mode_code == "1" else "constant_current",
            power_setpoint_mw=self._safe_float("p?") * 1000.0,
            measured_power_mw=self._safe_float("pa?") * 1000.0,
            current_a=self._safe_float("i?"),
            current_setpoint_a=self._safe_float("glc?"),
            interlock_open=self._safe_query("ilk?", "0") == "1",
            fault=fault,
            fault_label=FAULT_LABELS.get(fault, "unknown"),
            hours=self._safe_float("hrs?"),
            leds=decode_leds(leds_raw),
            max_power_mw=self.max_power_mw,
            last_error=self.last_error,
            model_info=info,
        )

    def _safe_query(self, command: str, default: str) -> str:
        try:
            return self._require().query(command)
        except Exception as exc:
            logger.debug("query %s failed: %s", command, exc)
            return default

    def _safe_float(self, command: str) -> float:
        try:
            return float(self._safe_query(command, "0"))
        except ValueError:
            return 0.0

    def snapshot(self) -> dict[str, Any]:
        if not self.connected:
            info = parse_model_number(self.default_model)
            return {
                "connected": False,
                "simulate": False,
                "port": "",
                "serial_number": "",
                "model": self.default_model,
                "firmware": "",
                "product": info["product"],
                "wavelength_nm": info["wavelength_nm"],
                "emission_on": False,
                "mode": "constant_power",
                "power_setpoint_mw": 0.0,
                "measured_power_mw": 0.0,
                "current_a": 0.0,
                "current_setpoint_a": 0.0,
                "interlock_open": False,
                "fault": 0,
                "fault_label": "no_fault",
                "hours": 0.0,
                "leds": decode_leds(0),
                "max_power_mw": self.max_power_mw,
                "last_error": self.last_error,
                "model_info": info,
            }
        return self.status().as_dict()
