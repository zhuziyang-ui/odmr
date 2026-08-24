"""Shared result types for laser link probing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ProbeOutcome(str, Enum):
    """Classification of a single command/response exchange."""

    SUPPORTED = "supported"
    SYNTAX_ERROR = "syntax-error"
    NO_RESPONSE = "no-response"
    LINK_ERROR = "link-error"
    SKIPPED = "skipped"

    @property
    def marker(self) -> str:
        return {
            ProbeOutcome.SUPPORTED: "OK  ",
            ProbeOutcome.SYNTAX_ERROR: "SYN ",
            ProbeOutcome.NO_RESPONSE: "----",
            ProbeOutcome.LINK_ERROR: "ERR ",
            ProbeOutcome.SKIPPED: "skip",
        }[self]


@dataclass(frozen=True)
class ProbeResult:
    """One probed command: what was sent, what came back, how it is read."""

    command: str
    description: str
    outcome: ProbeOutcome
    response: str = ""
    detail: str = ""

    @property
    def supported(self) -> bool:
        return self.outcome is ProbeOutcome.SUPPORTED
