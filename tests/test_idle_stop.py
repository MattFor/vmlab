"""Tests for vmlab idle-stop, keep, CPU busy detection and all-stop protection."""

from __future__ import annotations

import os
import time
import unittest
from pathlib import Path

from helpers import VmlabEnv


class IdleStopTests(unittest.TestCase):
	def setUp(self) -> None:
		self.env = VmlabEnv()
		self.addCleanup(self.env.cleanup)

	def test_keep_lifecycle_and_status_note(self) -> None:
		res = self.env.run("wayland", "keep", "2h", "waiting on build")
		self.assertEqual(res.returncode, 0)
		self.assertIn("wayland: kept until", res.stdout)
		self.assertIn("(waiting on build)", res.stdout)
		self.assertIn("(wayland is not running; the keep applies once it starts)", res.stdout)

		status = self.env.run("status")
		self.assertEqual(status.returncode, 0)
		self.assertIn("wayland: shut off (kept until ", status.stdout)
		self.assertIn(": waiting on build)", status.stdout)

		off = self.env.run("wayland", "keep", "off")
		self.assertEqual(off.returncode, 0)
		self.assertIn("keep ended", off.stdout)
		self.assertFalse((self.env.state_dir / "keep-wayland").exists())

	def test_expired_keep_is_removed(self) -> None:
		self.env.state_dir.mkdir(parents=True, exist_ok=True)
		keep_file = self.env.state_dir / "keep-wayland"
		keep_file.write_text(f"{int(time.time()) - 60} old reason\n", encoding="utf-8")

		res = self.env.eval_bash("keep_info wayland")
		self.assertNotEqual(res.returncode, 0)
		self.assertFalse(keep_file.exists())

	def test_corrupt_keep_file_is_cleaned(self) -> None:
		self.env.state_dir.mkdir(parents=True, exist_ok=True)
		keep_file = self.env.state_dir / "keep-wayland"
		keep_file.write_text("not-a-timestamp reason\n", encoding="utf-8")

		res = self.env.eval_bash("keep_info wayland")
		self.assertNotEqual(res.returncode, 0)
		self.assertFalse(keep_file.exists())

	def test_all_stop_respects_keep_unless_forced(self) -> None:
		self.env.add_stub(
			"pgrep",
			"""#!/usr/bin/env bash
if [ "$1" = "-x" ] && [ "$2" = "vmlab-wayland" ]; then echo 1111; exit 0; fi
if [ "$1" = "-x" ] && [ "$2" = "vmlab-systemd" ]; then
    [ -f "$VMLAB_STATE_DIR/stopped-systemd" ] && exit 1
    echo 2222; exit 0
fi
exit 1
""",
		)
		self.env.add_stub(
			"ssh",
			"""#!/usr/bin/env bash
printf 'ssh %s\\n' "$*" >> "$VMLAB_CALL_LOG"
touch "$VMLAB_STATE_DIR/stopped-systemd"
exit 0
""",
		)
		self.env.state_dir.mkdir(parents=True, exist_ok=True)

		self.assertEqual(self.env.run("wayland", "keep", "2h", "hold").returncode, 0)

		res = self.env.run("all", "stop", extra_env={"VMLAB_IDLE_MIN": "off"})
		self.assertEqual(res.returncode, 0)
		self.assertIn("wayland is kept (hold), skipped", res.stdout)
		self.assertIn("systemd is shut off", res.stdout)
		self.assertTrue((self.env.state_dir / "keep-wayland").exists())

		self.env.add_stub(
			"pgrep",
			"""#!/usr/bin/env bash
if [ "$1" = "-x" ] && [ "$2" = "vmlab-wayland" ]; then
    [ -f "$VMLAB_STATE_DIR/stopped-wayland" ] && exit 1
    echo 1111; exit 0
fi
exit 1
""",
		)
		self.env.add_stub(
			"ssh",
			"""#!/usr/bin/env bash
touch "$VMLAB_STATE_DIR/stopped-wayland"
exit 0
""",
		)
		forced = self.env.run("all", "stop", "--force", extra_env={"VMLAB_IDLE_MIN": "off"})
		self.assertEqual(forced.returncode, 0)
		self.assertIn("wayland is shut off", forced.stdout)
		self.assertFalse((self.env.state_dir / "keep-wayland").exists())

	def test_check_idle_logic(self) -> None:
		self.env.state_dir.mkdir(parents=True, exist_ok=True)
		stamp = self.env.state_dir / "used-wayland"

		# 1. Missing stamp gets created and does not stop
		res = self.env.eval_bash(
			'vm_busy() { return 1; }; stop() { echo "STOPPED:$1"; }; check_idle wayland',
			extra_env={"VMLAB_IDLE_MIN": "5"},
		)
		self.assertEqual(res.returncode, 0)
		self.assertNotIn("STOPPED:", res.stdout)
		self.assertTrue(stamp.exists())

		# 2. Fresh stamp (< idle_min) does not stop
		res = self.env.eval_bash(
			'vm_busy() { return 1; }; stop() { echo "STOPPED:$1"; }; check_idle wayland',
			extra_env={"VMLAB_IDLE_MIN": "5"},
		)
		self.assertEqual(res.returncode, 0)
		self.assertNotIn("STOPPED:", res.stdout)

		# 3. Old stamp + busy VM refreshes stamp and does not stop
		old = time.time() - 600
		os.utime(stamp, (old, old))
		res = self.env.eval_bash(
			'vm_busy() { return 0; }; stop() { echo "STOPPED:$1"; }; check_idle wayland',
			extra_env={"VMLAB_IDLE_MIN": "5"},
		)
		self.assertEqual(res.returncode, 0)
		self.assertNotIn("STOPPED:", res.stdout)
		self.assertGreater(stamp.stat().st_mtime, old)

		# 4. Old stamp + active keep refreshes stamp and does not stop
		os.utime(stamp, (old, old))
		(self.env.state_dir / "keep-wayland").write_text(f"{int(time.time()) + 3600} busy\n", encoding="utf-8")
		res = self.env.eval_bash(
			'vm_busy() { return 1; }; stop() { echo "STOPPED:$1"; }; check_idle wayland',
			extra_env={"VMLAB_IDLE_MIN": "5"},
		)
		self.assertEqual(res.returncode, 0)
		self.assertNotIn("STOPPED:", res.stdout)
		self.assertGreater(stamp.stat().st_mtime, old)
		(self.env.state_dir / "keep-wayland").unlink()

		# 5. Old stamp + idle + unkept stops VM and removes stamp
		os.utime(stamp, (old, old))
		res = self.env.eval_bash(
			'vm_busy() { return 1; }; stop() { echo "STOPPED:$1"; }; check_idle wayland',
			extra_env={"VMLAB_IDLE_MIN": "5"},
		)
		self.assertEqual(res.returncode, 0)
		self.assertIn("wayland: not used for 5 minutes, stopping it", res.stdout)
		self.assertIn("STOPPED:wayland", res.stdout)
		self.assertFalse(stamp.exists())

		# 6. idle-min=off never stops
		stamp.touch()
		os.utime(stamp, (old, old))
		res = self.env.eval_bash(
			'vm_busy() { return 1; }; stop() { echo "STOPPED:$1"; }; check_idle wayland',
			extra_env={"VMLAB_IDLE_MIN": "off"},
		)
		self.assertEqual(res.returncode, 0)
		self.assertNotIn("STOPPED:", res.stdout)
		self.assertTrue(stamp.exists())

	def test_only_a_real_viewer_keeps_windows_busy(self) -> None:
		# A shell whose command line names virt-manager is no viewer
		self.env.add_stub("pgrep", '#!/usr/bin/env bash\n[ "$1" = -x ] && [ -n "$VIEWER" ]\n')
		for viewer, code in (("", 1), ("1", 0)):
			with self.subTest(viewer=viewer):
				res = self.env.eval_bash("cpu_busy() { return 1; }; vm_busy win10", {"VIEWER": viewer})
				self.assertEqual(res.returncode, code, res.stderr)

	def test_cpu_busy_samples_and_thresholds(self) -> None:
		self.env.state_dir.mkdir(parents=True, exist_ok=True)
		res = self.env.eval_bash('cpu_busy wayland "" 50')
		self.assertEqual(res.returncode, 0)

		res = self.env.eval_bash('cpu_busy wayland "$$" 50')
		self.assertEqual(res.returncode, 1)
		self.assertTrue((self.env.state_dir / "cpu-wayland").exists())

		pid = os.getpid()
		stat_fields = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rsplit(") ", 1)[1].split()
		cur_ticks = int(stat_fields[11]) + int(stat_fields[12])
		clk_tck = os.sysconf("SC_CLK_TCK")
		old_ticks = cur_ticks - (10 * clk_tck)
		old_now = int(time.time()) - 10
		(self.env.state_dir / "cpu-wayland").write_text(f"{old_ticks} {old_now} {pid}\n", encoding="utf-8")
		busy = self.env.eval_bash(f"cpu_busy wayland {pid} 50")
		self.assertEqual(busy.returncode, 0)

		(self.env.state_dir / "cpu-wayland").write_text(f"{cur_ticks} {old_now} {pid}\n", encoding="utf-8")
		idle = self.env.eval_bash(f"cpu_busy wayland {pid} 50")
		self.assertEqual(idle.returncode, 1)


if __name__ == "__main__":
	unittest.main()
