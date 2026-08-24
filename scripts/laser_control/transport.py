"""Byte-level transports and the ASCII query layer shared by both vendors.

Cobolt 05-01 link parameters (manual D0106-R section 6.2): 115200 8N1, no flow
control, ``CR`` terminates commands, ``CR+LF`` terminates answers, commands are
case sensitive, the device never initiates communication and answers every
command exactly once.
"""

from __future__ import annotations

from typing import Callable, Protocol

DEFAULT_WRITE_TERMINATION = "\r"
DEFAULT_READ_TERMINATION = "\r\n"


class TransportError(RuntimeError):
    """Raised when the underlying byte stream fails."""


class Transport(Protocol):
    """Minimal byte stream: write bytes, read one terminated line."""

    def write(self, data: bytes) -> None: ...

    def readline(self) -> bytes: ...

    def close(self) -> None: ...


class SerialTransport:
    """pyserial-backed transport. ``pyserial`` is imported lazily.

    The project ships without ``pyserial`` today (see the research doc, section
    5.3), so importing this module must not fail on a machine that only needs
    the simulators.
    """

    def __init__(
        self,
        port: str,
        baudrate: int = 115200,
        timeout_s: float = 1.0,
    ) -> None:
        try:
            import serial  # noqa: PLC0415
        except ImportError as err:  # pragma: no cover - environment dependent
            raise TransportError(
                "pyserial is required for hardware access: pip install pyserial>=3.5"
            ) from err

        self.port = port
        self.baudrate = baudrate
        try:
            self._handle = serial.Serial(port, baudrate, timeout=timeout_s)
        except Exception as err:  # pragma: no cover - hardware dependent
            raise TransportError(f"cannot open {port} @ {baudrate}: {err}") from err

    def write(self, data: bytes) -> None:
        try:
            self._handle.write(data)
        except Exception as err:  # pragma: no cover - hardware dependent
            raise TransportError(f"write failed on {self.port}: {err}") from err

    def readline(self) -> bytes:
        try:
            return self._handle.readline()
        except Exception as err:  # pragma: no cover - hardware dependent
            raise TransportError(f"read failed on {self.port}: {err}") from err

    def close(self) -> None:
        try:
            self._handle.close()
        except Exception:  # pragma: no cover - hardware dependent
            pass


class SimulatedTransport:
    """In-process stand-in for a laser controller.

    ``responder`` receives one decoded command (terminator stripped) and returns
    the reply, or ``None`` to model a device that stays silent.
    """

    def __init__(
        self,
        responder: Callable[[str], str | None],
        *,
        baudrate: int = 115200,
        write_termination: str = DEFAULT_WRITE_TERMINATION,
        read_termination: str = DEFAULT_READ_TERMINATION,
        encoding: str = "ascii",
    ) -> None:
        self.responder = responder
        self.baudrate = baudrate
        self.write_termination = write_termination
        self.read_termination = read_termination
        self.encoding = encoding
        self.sent: list[str] = []
        self._rx = bytearray()
        self._pending = bytearray()
        self._closed = False

    def write(self, data: bytes) -> None:
        if self._closed:
            raise TransportError("transport is closed")
        self._pending.extend(data)
        terminator = self.write_termination.encode(self.encoding)
        while terminator and terminator in self._pending:
            raw, _, rest = bytes(self._pending).partition(terminator)
            self._pending = bytearray(rest)
            command = raw.decode(self.encoding, errors="replace").strip()
            self.sent.append(command)
            reply = self.responder(command)
            if reply is not None:
                self._rx.extend(
                    (reply + self.read_termination).encode(self.encoding, errors="replace")
                )

    def readline(self) -> bytes:
        terminator = self.read_termination.encode(self.encoding)
        index = bytes(self._rx).find(terminator)
        if index < 0:
            # Model a read timeout: nothing terminated is waiting.
            line, self._rx = bytes(self._rx), bytearray()
            return line
        end = index + len(terminator)
        line = bytes(self._rx[:end])
        del self._rx[:end]
        return line

    def close(self) -> None:
        self._closed = True


class LaserLink:
    """ASCII request/response layer over a :class:`Transport`."""

    def __init__(
        self,
        transport: Transport,
        *,
        write_termination: str = DEFAULT_WRITE_TERMINATION,
        read_termination: str = DEFAULT_READ_TERMINATION,
        encoding: str = "ascii",
    ) -> None:
        self.transport = transport
        self.write_termination = write_termination
        self.read_termination = read_termination
        self.encoding = encoding

    def write(self, command: str) -> None:
        payload = (command + self.write_termination).encode(self.encoding)
        self.transport.write(payload)

    def query(self, command: str) -> str:
        """Send ``command`` and return the stripped reply ("" on timeout)."""
        self.write(command)
        raw = self.transport.readline()
        return raw.decode(self.encoding, errors="replace").strip()

    def close(self) -> None:
        self.transport.close()

    def __enter__(self) -> "LaserLink":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()
