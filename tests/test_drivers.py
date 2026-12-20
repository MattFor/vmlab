"""Tests for QMP event builders, qmp-input, win-input and mac-monitor drivers."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import qmp_events
from helpers import DRIVERS_DIR, REPO_ROOT, load_script_module

qmp_input_mod: Any = load_script_module("qmp_input", DRIVERS_DIR / "qmp-input.py")
win_input_mod: Any = load_script_module("win_input", DRIVERS_DIR / "win-input.py")
mac_monitor_mod: Any = load_script_module("mac_monitor", DRIVERS_DIR / "mac-monitor.py")


class DriverTests(unittest.TestCase):
	def test_parse_screen_and_scaling(self) -> None:
		self.assertEqual(qmp_events.parse_screen(None, (1920, 1080)), (1920, 1080))
		self.assertEqual(qmp_events.parse_screen("1280x800", (1920, 1080)), (1280, 800))
		self.assertEqual(qmp_events.parse_screen("2560X1440", (1920, 1080)), (2560, 1440))
		with self.assertRaises(ValueError):
			qmp_events.parse_screen("1920", (1920, 1080))
		with self.assertRaises(ValueError):
			qmp_events.parse_screen("1x1080", (1920, 1080))

		self.assertEqual(qmp_events.scale_axis(0, 1920), 0)
		self.assertEqual(qmp_events.scale_axis(1919, 1920), 32767)
		self.assertEqual(qmp_events.scale_axis(1279, 1280), 32767)
		self.assertEqual(
			qmp_events.abs_move_events(960, 540, 1920, 1080),
			[
				{"type": "abs", "data": {"axis": "x", "value": int(960 * 32767 / 1919)}},
				{"type": "abs", "data": {"axis": "y", "value": int(540 * 32767 / 1079)}},
			],
		)

	def test_chords_aliases_and_char_mapping(self) -> None:
		self.assertEqual(qmp_events.chord_codes("cmd-opt-enter"), ["meta_l", "alt", "ret"])
		self.assertEqual(qmp_events.chord_codes("win-space"), ["meta_l", "spc"])
		ev = qmp_events.chord_events("ctrl-shift-a")
		self.assertEqual(
			[(e["data"]["key"]["data"], e["data"]["down"]) for e in ev],
			[
				("ctrl", True),
				("shift", True),
				("a", True),
				("a", False),
				("shift", False),
				("ctrl", False),
			],
		)

		self.assertEqual(qmp_events.char_to_chord("a"), "a")
		self.assertEqual(qmp_events.char_to_chord("A"), "shift-a")
		self.assertEqual(qmp_events.char_to_chord("7"), "7")
		self.assertEqual(qmp_events.char_to_chord(" "), "spc")
		self.assertEqual(qmp_events.char_to_chord("\n"), "ret")
		self.assertEqual(qmp_events.char_to_chord(":"), "shift-semicolon")
		self.assertEqual(qmp_events.char_to_chord("?"), "shift-slash")
		with self.assertRaises(ValueError):
			qmp_events.char_to_chord("é")

	def test_parse_steps_valid_and_invalid(self) -> None:
		steps = qmp_events.parse_steps(
			[
				"move",
				"10",
				"20",
				"click",
				"30",
				"40",
				"dclick",
				"50",
				"60",
				"rclick",
				"70",
				"80",
				"drag",
				"1",
				"2",
				"3",
				"4",
				"key",
				"ctrl-l",
				"down",
				"win",
				"up",
				"cmd",
				"wheel",
				"-2",
				"type",
				"Hi!",
				"wait",
				"0.5",
			]
		)
		self.assertEqual(
			steps,
			[
				("move", 10.0, 20.0),
				("click", 30.0, 40.0, "left", 1),
				("click", 50.0, 60.0, "left", 2),
				("click", 70.0, 80.0, "right", 1),
				("drag", 1.0, 2.0, 3.0, 4.0),
				("key", "ctrl-l"),
				("down", "meta_l"),
				("up", "meta_l"),
				("wheel", -2),
				("type", "Hi!"),
				("wait", 0.5),
			],
		)

		for bad in (
			["click", "10"],
			["drag", "1", "2", "3"],
			["key"],
			["down"],
			["wheel"],
			["type"],
			["wait"],
			["nope"],
		):
			with self.subTest(bad=bad), self.assertRaises(ValueError):
				qmp_events.parse_steps(bad)

	def test_qmp_input_over_unix_socket(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			sock_path = Path(td) / "test.qmp"
			received: list[dict[str, Any]] = []

			def serve(srv: socket.socket) -> None:
				conn, _ = srv.accept()
				with conn:
					f = conn.makefile("rwb")
					f.write(b'{"QMP": {"version": {"qemu": {"major": 9}}}}\n')
					f.flush()
					for line in f:
						msg = json.loads(line)
						received.append(msg)
						# Send an async event before replying to verify the client ignores events
						f.write(b'{"event": "RTC_CHANGE", "data": {}}\n')
						f.write(b'{"return": {}}\n')
						f.flush()

			with socket.socket(socket.AF_UNIX) as srv:
				srv.bind(str(sock_path))
				srv.listen(1)
				thread = threading.Thread(target=serve, args=(srv,), daemon=True)
				thread.start()

				with socket.socket(socket.AF_UNIX) as cli:
					cli.connect(str(sock_path))
					with cli.makefile("rwb") as stream:
						client = qmp_input_mod.QmpClient(stream)
						client.handshake()
						steps = qmp_events.parse_steps(
							[
								"click",
								"100",
								"200",
								"drag",
								"0",
								"0",
								"100",
								"100",
								"key",
								"cmd-a",
								"wheel",
								"2",
								"type",
								"A!",
							]
						)
						qmp_input_mod.run_steps(client, steps, 1920, 1080, sleep=lambda _: None)

				thread.join(timeout=2)

			self.assertEqual(received[0], {"execute": "qmp_capabilities"})
			self.assertEqual(received[1]["execute"], "input-send-event")
			self.assertEqual(received[1]["arguments"]["events"][0]["type"], "abs")
			self.assertEqual(
				received[2]["arguments"]["events"], [{"type": "btn", "data": {"down": True, "button": "left"}}]
			)
			self.assertEqual(
				received[3]["arguments"]["events"], [{"type": "btn", "data": {"down": False, "button": "left"}}]
			)

			key_events = [
				(e["data"]["key"]["data"], e["data"]["down"])
				for msg in received
				if msg["execute"] == "input-send-event"
				for e in msg["arguments"]["events"]
				if e["type"] == "key"
			]
			self.assertEqual(key_events[:4], [("meta_l", True), ("a", True), ("a", False), ("meta_l", False)])

			wheel_events = [
				(e["data"]["button"], e["data"]["down"])
				for msg in received
				if msg["execute"] == "input-send-event"
				for e in msg["arguments"]["events"]
				if e["type"] == "btn" and e["data"]["button"].startswith("wheel-")
			]
			self.assertEqual(
				wheel_events,
				[("wheel-up", True), ("wheel-up", False), ("wheel-up", True), ("wheel-up", False)],
			)

	def test_qmp_input_requires_qmp_env(self) -> None:
		clean_env = {k: v for k, v in os.environ.items() if k not in ("QMP", "VMLAB_QMP")}
		with mock.patch.dict(os.environ, clean_env, clear=True), self.assertRaises(SystemExit) as ctx:
			qmp_input_mod.main(["wait", "0"])
		self.assertIn("QMP socket path is required", str(ctx.exception))

	def test_win_input_builds_virsh_commands_and_batches_chords(self) -> None:
		calls: list[list[str]] = []

		def fake_run(argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
			calls.append(argv)
			return subprocess.CompletedProcess(argv, 0, '{"return":{}}', "")

		client = win_input_mod.VirshQmpClient("WinTest", "qemu:///session", runner=fake_run)
		steps = qmp_events.parse_steps(
			["move", "640", "400", "key", "win-r", "down", "shift", "up", "shift", "type", "B"]
		)
		win_input_mod.run_steps(client, steps, 1280, 800, sleep=lambda _: None)

		self.assertEqual(len(calls), 5)
		for argv in calls:
			self.assertEqual(argv[:5], ["virsh", "-c", "qemu:///session", "qemu-monitor-command", "WinTest"])

		chord_payload = json.loads(calls[1][5])
		self.assertEqual(chord_payload["execute"], "input-send-event")
		self.assertEqual(
			[(e["data"]["key"]["data"], e["data"]["down"]) for e in chord_payload["arguments"]["events"]],
			[("meta_l", True), ("r", True), ("r", False), ("meta_l", False)],
		)

		type_payload = json.loads(calls[4][5])
		self.assertEqual(
			[(e["data"]["key"]["data"], e["data"]["down"]) for e in type_payload["arguments"]["events"]],
			[("shift", True), ("b", True), ("b", False), ("shift", False)],
		)

	def test_mac_monitor_over_unix_socket(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			sock_path = Path(td) / "mon.sock"
			seen: list[str] = []

			def serve(srv: socket.socket) -> None:
				conn, _ = srv.accept()
				with conn:
					conn.sendall(b"QEMU 9.0 monitor\r\n(qemu) ")
					while True:
						data = conn.recv(4096)
						if not data:
							break
						cmd = data.decode().strip()
						seen.append(cmd)
						conn.sendall(b"\x1b[Kinfo status\r\nVM status: running\r\n(qemu) ")

			with socket.socket(socket.AF_UNIX) as srv:
				srv.bind(str(sock_path))
				srv.listen(1)
				thread = threading.Thread(target=serve, args=(srv,), daemon=True)
				thread.start()

				sleeps: list[float] = []
				with socket.socket(socket.AF_UNIX) as cli:
					cli.connect(str(sock_path))
					cli.settimeout(2)
					out = mac_monitor_mod.run_commands(
						cli,
						["info status", "sleep 0.2", "screendump /tmp/x.ppm"],
						sleep=sleeps.append,
					)

				thread.join(timeout=2)

			self.assertEqual(seen, ["info status", "screendump /tmp/x.ppm"])
			self.assertEqual(sleeps, [0.2])
			self.assertEqual(out, ["VM status: running", "VM status: running"])

	def test_mac_monitor_requires_monitor_env(self) -> None:
		clean_env = {k: v for k, v in os.environ.items() if k not in ("MONITOR", "VMLAB_MONITOR")}
		with mock.patch.dict(os.environ, clean_env, clear=True), self.assertRaises(SystemExit) as ctx:
			mac_monitor_mod.main(["info status"])
		self.assertIn("monitor socket path is required", str(ctx.exception))

	def test_gnome_scale_arg_validation(self) -> None:
		res = subprocess.run(
			["python3", str(REPO_ROOT / "guest" / "gnome-scale.py")],
			capture_output=True,
			text=True,
			check=False,
		)
		self.assertNotEqual(res.returncode, 0)
		self.assertIn("usage: gnome-scale.py SCALE", res.stderr)


if __name__ == "__main__":
	unittest.main()
