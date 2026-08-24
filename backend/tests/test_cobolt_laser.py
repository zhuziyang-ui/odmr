import json
import subprocess
import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.schemas.instruments import LaserConfigRequest, LaserConnectRequest
from backend.app.services.cobolt_laser import (
    CoboltLaserController,
    CoboltLaserError,
    SimulatedCoboltTransport,
    parse_model_number,
)
from backend.app.services.instrument_manager import InstrumentManager


class ModelParseTests(unittest.TestCase):
    def test_samba_500_usb_cdrh(self) -> None:
        info = parse_model_number("0532-05-01-0500-700")
        self.assertEqual(info["wavelength_nm"], 532)
        self.assertEqual(info["nominal_power_mw"], 500)
        self.assertEqual(info["link"], "usb")
        self.assertEqual(info["compliance"], "cdrh")
        self.assertEqual(info["product"], "Cobolt Samba")


class SimulatorProtocolTests(unittest.TestCase):
    def test_turn_on_set_power_and_measure(self) -> None:
        laser = CoboltLaserController()
        status = laser.connect(port="SIM", simulate=True)
        self.assertTrue(status.connected)
        self.assertFalse(status.emission_on)
        laser.set_power_mw(80)
        laser.turn_on()
        now = laser.status()
        self.assertTrue(now.emission_on)
        self.assertAlmostEqual(now.power_setpoint_mw, 80.0, places=3)
        self.assertAlmostEqual(now.measured_power_mw, 80.0, places=3)
        laser.turn_off()
        self.assertFalse(laser.is_on())

    def test_rejects_power_above_cap(self) -> None:
        laser = CoboltLaserController(max_power_mw=500)
        laser.connect(simulate=True)
        with self.assertRaises(CoboltLaserError) as ctx:
            laser.set_power_mw(501)
        self.assertIn("超出上限", str(ctx.exception))

    def test_interlock_blocks_emission(self) -> None:
        laser = CoboltLaserController()
        laser.connect(simulate=True)
        transport = laser._transport
        assert isinstance(transport, SimulatedCoboltTransport)
        transport.interlock_open = True
        with self.assertRaises(CoboltLaserError) as ctx:
            laser.turn_on()
        self.assertIn("联锁", str(ctx.exception))

    def test_fault_must_be_cleared(self) -> None:
        laser = CoboltLaserController()
        laser.connect(simulate=True)
        transport = laser._transport
        assert isinstance(transport, SimulatedCoboltTransport)
        transport.fault = 1
        with self.assertRaises(CoboltLaserError):
            laser.turn_on()
        laser.clear_fault()
        laser.turn_on()
        self.assertTrue(laser.is_on())

    def test_serial_number_mismatch(self) -> None:
        laser = CoboltLaserController()
        with self.assertRaises(CoboltLaserError):
            laser.connect(simulate=True, serial_number="WRONG")

    def test_discover_includes_simulator(self) -> None:
        ports = CoboltLaserController.discover()
        self.assertTrue(any(item["port"] == "SIM" for item in ports))


class InstrumentManagerLaserTests(unittest.TestCase):
    def test_connect_configure_and_dashboard(self) -> None:
        manager = InstrumentManager()
        connected = manager.connect_laser(
            LaserConnectRequest(port="SIM", simulate=True, max_power_mw=500)
        )
        self.assertTrue(connected["success"])
        updated = manager.update_laser(
            LaserConfigRequest(power_mw=64, mode="constant_power", emission_on=True)
        )
        self.assertTrue(updated["success"], updated["message"])
        self.assertTrue(updated["data"]["emission_on"])
        self.assertAlmostEqual(updated["data"]["power_setpoint_mw"], 64.0, places=3)
        dash = manager.get_dashboard()
        self.assertTrue(dash["laser"]["connected"])
        self.assertTrue(dash["capabilities"]["cobolt"])
        stopped = manager.update_laser(LaserConfigRequest(emission_on=False))
        self.assertFalse(stopped["data"]["emission_on"])
        manager.disconnect_laser()
        self.assertFalse(manager.laser_state["connected"])

    def test_update_without_connection_fails(self) -> None:
        manager = InstrumentManager()
        result = manager.update_laser(LaserConfigRequest(emission_on=True))
        self.assertFalse(result["success"])


class LaserApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        from backend.app.services.instrument_manager import manager

        if manager.laser.connected:
            manager.disconnect_laser()

    def tearDown(self) -> None:
        from backend.app.services.instrument_manager import manager

        if manager.laser.connected:
            manager.disconnect_laser()

    def test_discover_connect_config_status(self) -> None:
        discover = self.client.get("/api/instruments/laser/discover")
        self.assertEqual(discover.status_code, 200)
        self.assertTrue(discover.json()["success"])

        connect = self.client.post(
            "/api/instruments/laser/connect",
            json={"port": "SIM", "simulate": True, "max_power_mw": 500},
        )
        self.assertEqual(connect.status_code, 200)
        self.assertTrue(connect.json()["success"], connect.text)

        config = self.client.post(
            "/api/instruments/laser/config",
            json={"power_mw": 50, "emission_on": True, "mode": "constant_power"},
        )
        self.assertTrue(config.json()["success"], config.text)
        self.assertTrue(config.json()["data"]["emission_on"])

        status = self.client.get("/api/instruments/laser/status")
        self.assertTrue(status.json()["data"]["connected"])
        dashboard = self.client.get("/api/instruments/dashboard")
        self.assertIn("laser", dashboard.json())
        self.assertTrue(dashboard.json()["laser"]["connected"])

        over = self.client.post("/api/instruments/laser/config", json={"power_mw": 800})
        self.assertFalse(over.json()["success"])

        disconnect = self.client.post("/api/instruments/laser/disconnect")
        self.assertTrue(disconnect.json()["success"])


class CliTests(unittest.TestCase):
    def test_simulate_status(self) -> None:
        script = Path(__file__).resolve().parents[2] / "scripts" / "cobolt_cli.py"
        result = subprocess.run(
            [sys.executable, str(script), "--simulate", "status"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["connected"])
        self.assertEqual(payload["model"], "0532-05-01-0500-700")


if __name__ == "__main__":
    unittest.main()
