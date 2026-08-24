#!/usr/bin/env python3
"""Standalone Cobolt Samba control. Works without the web UI.

Examples:

    python scripts/cobolt_cli.py --simulate status
    python scripts/cobolt_cli.py --simulate --power 80 --on
    python scripts/cobolt_cli.py --port COM5 --power 50 --on
    python scripts/cobolt_cli.py --simulate --off
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.services.cobolt_laser import CoboltLaserController, CoboltLaserError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Control a Cobolt 05-01 / Samba laser over serial.")
    parser.add_argument("--port", default="SIM", help="COM port, /dev/ttyUSB0, or SIM")
    parser.add_argument("--simulate", action="store_true", help="Use the built-in simulator")
    parser.add_argument("--serial", default="", help="Optional serial-number check")
    parser.add_argument("--max-power", type=float, default=500.0, help="Safety cap in mW")
    parser.add_argument("--power", type=float, help="Setpoint in mW")
    parser.add_argument("--current", type=float, help="Current setpoint in A")
    parser.add_argument("--mode", choices=["constant_power", "constant_current"])
    parser.add_argument("--on", action="store_true", help="Turn emission on")
    parser.add_argument("--off", action="store_true", help="Turn emission off")
    parser.add_argument("--clear-fault", action="store_true")
    parser.add_argument("action", nargs="?", default="status", choices=["status", "discover"])
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.action == "discover":
        print(json.dumps(CoboltLaserController.discover(), indent=2, ensure_ascii=False))
        return 0

    laser = CoboltLaserController(max_power_mw=args.max_power)
    try:
        laser.connect(
            port=args.port,
            simulate=args.simulate or args.port.upper() == "SIM",
            serial_number=args.serial,
            max_power_mw=args.max_power,
        )
        if args.clear_fault or args.mode or args.power is not None or args.current is not None or args.on or args.off:
            laser.apply(
                emission_on=True if args.on else (False if args.off else None),
                power_mw=args.power,
                mode=args.mode,
                current_a=args.current,
                clear_fault=args.clear_fault,
            )
        print(json.dumps(laser.snapshot(), indent=2, ensure_ascii=False))
    except CoboltLaserError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        # Status / --on must not force the beam off when the CLI exits.
        laser.disconnect(turn_off=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
