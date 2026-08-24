"""Offline tests for the 532 nm pump-laser probe tooling.

Everything runs against the in-process simulators, so no hardware and no
``pyserial`` install is required.
"""

import contextlib
import io
import unittest

from scripts.laser_control.cni import (
    CANDIDATE_BAUDRATES,
    CANDIDATE_TERMINATIONS,
    DEFAULT_PROBE_STRINGS,
    scan_cni_link,
)
from scripts.laser_control.cobolt import (
    EMISSION_COMMANDS,
    Cobolt0501,
    assess_pycobolt_compatibility,
    classify_response,
    probe_cobolt,
)
from scripts.laser_control.probe import format_probe_table, main
from scripts.laser_control.probe_types import ProbeOutcome
from scripts.laser_control.simulators import (
    SYNTAX_ERROR,
    CniLinkingSimulator,
    Cobolt0501Simulator,
    Cobolt0601Simulator,
)
from scripts.laser_control.transport import (
    LaserLink,
    SimulatedTransport,
    TransportError,
)


def _link(simulator) -> LaserLink:
    return LaserLink(SimulatedTransport(simulator))


class ResponseClassificationTests(unittest.TestCase):
    def test_syntax_error_string_from_manual_is_detected(self) -> None:
        self.assertIs(classify_response(SYNTAX_ERROR), ProbeOutcome.SYNTAX_ERROR)
        self.assertIs(
            classify_response("Syntax error: illegal command"),
            ProbeOutcome.SYNTAX_ERROR,
        )

    def test_empty_reply_is_a_timeout(self) -> None:
        self.assertIs(classify_response(""), ProbeOutcome.NO_RESPONSE)

    def test_value_reply_is_supported(self) -> None:
        self.assertIs(classify_response("0.5000"), ProbeOutcome.SUPPORTED)
        self.assertIs(classify_response("OK"), ProbeOutcome.SUPPORTED)


class TransportTests(unittest.TestCase):
    def test_write_splits_on_cr_and_reply_uses_crlf(self) -> None:
        transport = SimulatedTransport(Cobolt0501Simulator())
        transport.write(b"sn?\r")
        self.assertEqual(transport.sent, ["sn?"])
        self.assertEqual(transport.readline(), b"112233\r\n")

    def test_partial_write_is_buffered_until_terminator(self) -> None:
        transport = SimulatedTransport(Cobolt0501Simulator())
        transport.write(b"sn")
        self.assertEqual(transport.sent, [])
        self.assertEqual(transport.readline(), b"")
        transport.write(b"?\r")
        self.assertEqual(transport.sent, ["sn?"])
        self.assertEqual(transport.readline(), b"112233\r\n")

    def test_query_strips_terminators(self) -> None:
        with _link(Cobolt0501Simulator()) as link:
            self.assertEqual(link.query("sn?"), "112233")


class Cobolt0501ProbeTests(unittest.TestCase):
    """The pessimistic case: only the documented 05-01 commands answer."""

    def setUp(self) -> None:
        self.simulator = Cobolt0501Simulator()
        self.link = _link(self.simulator)
        self.results = probe_cobolt(self.link)
        self.by_command = {result.command: result for result in self.results}

    def tearDown(self) -> None:
        self.link.close()

    def test_documented_commands_all_answer(self) -> None:
        documented = [
            "sn?",
            "l?",
            "p?",
            "pa?",
            "i?",
            "glc?",
            "ilk?",
            "leds?",
            "f?",
            "hrs?",
        ]
        for command in documented:
            with self.subTest(command=command):
                self.assertTrue(self.by_command[command].supported)

    def test_identify_commands_are_rejected(self) -> None:
        for command in ("gfv?", "glm?"):
            with self.subTest(command=command):
                self.assertIs(
                    self.by_command[command].outcome, ProbeOutcome.SYNTAX_ERROR
                )

    def test_oem_only_commands_are_rejected_on_cdrh_unit(self) -> None:
        for command in ("@cobas?", "@cobasdr?"):
            with self.subTest(command=command):
                self.assertIs(
                    self.by_command[command].outcome, ProbeOutcome.SYNTAX_ERROR
                )

    def test_pycobolt_is_reported_incompatible_with_reason(self) -> None:
        compatible, verdict = assess_pycobolt_compatibility(self.results)
        self.assertFalse(compatible)
        self.assertIn("gfv?", verdict)
        self.assertIn("Not a Cobolt laser", verdict)

    def test_probe_never_sends_emission_commands(self) -> None:
        sent = self.link.transport.sent
        for spec in EMISSION_COMMANDS:
            with self.subTest(command=spec.command):
                self.assertNotIn(spec.command, sent)
        self.assertFalse(any(item.startswith(("p ", "slc ")) for item in sent))

    def test_probe_leaves_laser_off(self) -> None:
        self.assertFalse(self.simulator.on)

    def test_table_renders_every_probed_command(self) -> None:
        table = format_probe_table(self.results)
        for result in self.results:
            self.assertIn(result.command, table)


class Cobolt0601ProbeTests(unittest.TestCase):
    """The optimistic case: identification commands answer, pycobolt works."""

    def test_pycobolt_is_reported_compatible(self) -> None:
        with _link(Cobolt0601Simulator(firmware="1.4.2")) as link:
            compatible, verdict = assess_pycobolt_compatibility(probe_cobolt(link))
        self.assertTrue(compatible)
        self.assertIn("1.4.2", verdict)
        self.assertIn("0532-06-01-0500-100", verdict)

    def test_missing_model_number_is_still_incompatible(self) -> None:
        """gfv? passing but glm? failing leaves pycobolt.modelnumber = None."""

        class GfvOnly(Cobolt0601Simulator):
            def __call__(self, command: str):
                if command == "glm?":
                    return SYNTAX_ERROR
                return super().__call__(command)

        with _link(GfvOnly()) as link:
            compatible, verdict = assess_pycobolt_compatibility(probe_cobolt(link))
        self.assertFalse(compatible)
        self.assertIn("TypeError", verdict)


class Cobolt0501DriverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.simulator = Cobolt0501Simulator()
        self.link = _link(self.simulator)
        self.laser = Cobolt0501(self.link)

    def tearDown(self) -> None:
        self.link.close()

    def test_power_api_is_mw_while_wire_protocol_is_w(self) -> None:
        self.laser.set_power_mw(200.0)
        self.assertAlmostEqual(self.simulator.power_setpoint_w, 0.2, places=9)
        self.assertAlmostEqual(self.laser.power_setpoint_mw(), 200.0, places=6)

    def test_power_setpoint_is_clamped_to_nominal_by_device(self) -> None:
        self.laser.set_power_mw(900.0)
        self.assertAlmostEqual(self.simulator.power_setpoint_w, 0.5, places=9)

    def test_current_api_is_ma_while_wire_protocol_is_a(self) -> None:
        self.laser.set_current_ma(1500.0)
        self.assertAlmostEqual(self.simulator.current_setpoint_a, 1.5, places=9)
        self.assertAlmostEqual(self.laser.current_setpoint_ma(), 1500.0, places=6)

    def test_turn_on_then_measured_power_tracks_setpoint(self) -> None:
        self.laser.constant_power_mode()
        self.laser.set_power_mw(250.0)
        self.assertAlmostEqual(self.laser.measured_power_mw(), 0.0, places=6)
        self.laser.turn_on()
        self.assertTrue(self.laser.is_on())
        self.assertAlmostEqual(self.laser.measured_power_mw(), 250.0, places=6)
        self.laser.turn_off()
        self.assertFalse(self.laser.is_on())

    def test_led_bits_decode(self) -> None:
        self.assertEqual(
            self.laser.led_bits(),
            {"power_on": True, "laser_on": False, "laser_lock": False, "error": False},
        )
        self.laser.turn_on()
        self.assertEqual(
            self.laser.led_bits(),
            {"power_on": True, "laser_on": True, "laser_lock": True, "error": False},
        )

    def test_open_interlock_blocks_turn_on_without_retry(self) -> None:
        link = _link(Cobolt0501Simulator(interlock_open=True))
        laser = Cobolt0501(link)
        self.assertTrue(laser.interlock_open())
        self.assertEqual(laser.fault_code(), 3)
        with self.assertRaises(TransportError) as ctx:
            laser.turn_on()
        self.assertIn("key switch", str(ctx.exception))
        self.assertNotIn("@cob1", link.transport.sent)
        link.close()

    def test_clear_fault_does_not_recover_open_interlock(self) -> None:
        link = _link(Cobolt0501Simulator(interlock_open=True))
        laser = Cobolt0501(link)
        laser.clear_fault()
        self.assertEqual(laser.fault_code(), 3)
        link.close()

    def test_unsupported_command_raises(self) -> None:
        with self.assertRaises(TransportError):
            self.laser._query("gfv?")

    def test_snapshot_reports_every_field(self) -> None:
        snapshot = self.laser.snapshot()
        self.assertEqual(
            set(snapshot),
            {
                "serial_number",
                "on",
                "interlock_open",
                "fault_code",
                "leds",
                "power_setpoint_mw",
                "measured_power_mw",
                "current_setpoint_ma",
                "measured_current_ma",
                "operating_hours",
            },
        )
        self.assertEqual(snapshot["serial_number"], "112233")
        self.assertFalse(snapshot["on"])


class CniScanTests(unittest.TestCase):
    def _factory(self, device: CniLinkingSimulator):
        return lambda baudrate: SimulatedTransport(
            device.responder_for(baudrate), baudrate=baudrate
        )

    def test_scan_finds_only_the_real_baudrate(self) -> None:
        device = CniLinkingSimulator(baudrate=19200)
        report = scan_cni_link(self._factory(device))
        self.assertTrue(report.responded)
        self.assertEqual(report.baudrates_with_response(), [19200])
        self.assertIn("19200", report.summary())

    def test_scan_covers_every_combination(self) -> None:
        device = CniLinkingSimulator(baudrate=19200)
        report = scan_cni_link(self._factory(device))
        expected = (
            len(CANDIDATE_BAUDRATES)
            * len(CANDIDATE_TERMINATIONS)
            * len(DEFAULT_PROBE_STRINGS)
        )
        self.assertEqual(report.attempted, expected)

    def test_front_panel_not_in_rs232_mode_yields_nothing(self) -> None:
        device = CniLinkingSimulator(baudrate=19200, rs232_mode_selected=False)
        report = scan_cni_link(self._factory(device))
        self.assertFalse(report.responded)
        self.assertIn("RS-232", report.summary())

    def test_hit_exposes_raw_bytes(self) -> None:
        device = CniLinkingSimulator(baudrate=9600, echo_prefix="CNI")
        report = scan_cni_link(self._factory(device), baudrates=(9600,))
        hit = report.hits[0]
        self.assertTrue(hit.printable.startswith("CNI:"))
        self.assertRegex(hit.hex_bytes, r"^[0-9a-f]{2}( [0-9a-f]{2})*$")

    def test_default_probe_strings_are_query_shaped(self) -> None:
        for probe in DEFAULT_PROBE_STRINGS:
            with self.subTest(probe=probe):
                self.assertTrue(probe.endswith("?") or probe == "?")


class CliTests(unittest.TestCase):
    def test_every_simulation_target_exits_zero(self) -> None:
        for target in ("cobolt-05-01", "cobolt-06-01", "cni-linking"):
            with self.subTest(target=target):
                captured = io.StringIO()
                with contextlib.redirect_stdout(captured):
                    exit_code = main(["--simulate", target])
                self.assertEqual(exit_code, 0)
                self.assertIn("---", captured.getvalue())

    def test_hardware_mode_requires_port_and_vendor(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                main(["--vendor", "cobolt"])


if __name__ == "__main__":
    unittest.main()
