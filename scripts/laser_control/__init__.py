"""532 nm pump-laser serial link probing (Cobolt 05-01 / CNI RS-232).

Companion tooling for ``docs/laser_python_control_research.md``. The research
left two questions that can only be closed against real hardware:

* Cobolt: does the Gen 5b 05-01 controller answer ``gfv?`` / ``glm?``? That
  answer decides whether ``pycobolt`` connects at all (its ``_identify_()``
  raises ``RuntimeError("Not a Cobolt laser")`` on a syntax error).
* CNI: baud rate, terminators and command syntax are undocumented.

Everything here runs offline against built-in simulators, so the tool can be
validated before the lasers arrive.
"""

from __future__ import annotations

__all__ = [
    "LaserLink",
    "ProbeOutcome",
    "ProbeResult",
    "SimulatedTransport",
    "SerialTransport",
]

from .transport import (  # noqa: E402
    LaserLink,
    SerialTransport,
    SimulatedTransport,
)
from .probe_types import ProbeOutcome, ProbeResult  # noqa: E402
