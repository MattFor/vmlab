"""Tests for vmlab CLI argument parsing, help/version, remote forwarding and install.sh."""

from __future__ import annotations

import hashlib
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import REPO_ROOT, VmlabEnv


class VmlabCliTests(unittest.TestCase):
	def setUp(self) -> None:
		self.env = VmlabEnv()
		self.addCleanup(self.env.cleanup)

	def test_help_and_version(self) -> None:
		version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
		for flag in ("-h", "--help", "help"):
			res = self.env.run(flag)
			self.assertEqual(res.returncode, 0)
			self.assertIn("vmlab status", res.stdout)
			self.assertIn("vmlab OS start", res.stdout)

		empty = self.env.run()
		self.assertEqual(empty.returncode, 0)
		self.assertIn("vmlab status", empty.stdout)

		for flag in ("-V", "--version", "version"):
			res = self.env.run(flag)
			self.assertEqual(res.returncode, 0)
			self.assertEqual(res.stdout.strip(), f"vmlab {version}")

	def test_help_and_version_bypass_remote_forwarding(self) -> None:
		self.env.config_file.write_text("remote-host = unreachable@example\n", encoding="utf-8")
		self.env.add_stub("ssh", "#!/usr/bin/env bash\nexit 99\n")
		self.assertEqual(self.env.run("--help").returncode, 0)
		self.assertEqual(self.env.run("--version").returncode, 0)

	def test_status_lists_all_configured_vms(self) -> None:
		res = self.env.run("status")
		self.assertEqual(res.returncode, 0)
		expected = [
			"win: shut off",
			"win10: shut off",
			"mac: shut off",
			"wayland: shut off",
			"hyprland: shut off",
			"systemd: shut off",
			"kde: shut off",
			"ubuntu: shut off",
			"cinnamon: shut off",
			"alpine: shut off",
		]
		self.assertEqual(res.stdout.strip().splitlines(), expected)

	def test_status_reports_libvirt_off(self) -> None:
		self.env.add_stub("virsh", "#!/usr/bin/env bash\nexit 1\n")
		res = self.env.run("status")
		self.assertEqual(res.returncode, 0)
		self.assertIn("win: unknown (libvirt off)", res.stdout)
		self.assertIn("win10: unknown (libvirt off)", res.stdout)

	def test_argument_validation_errors(self) -> None:
		cases = [
			(["wayland"], "usage:"),
			(["wayland", "bogus"], "unknown command 'bogus'"),
			(["wayland", "start", "--nope"], "unknown option for start"),
			(["wayland", "gui", "extra"], "gui takes no extra arguments"),
			(["wayland", "stop", "--force"], "stop takes no extra arguments"),
			(["all", "stop", "--bogus"], "unknown option for stop"),
			(["wayland", "sync", "/tmp"], "sync DIR NAME"),
			(["wayland", "sync", "/tmp", "../escape"], "NAME must be one folder name"),
			(["wayland", "sync", "/tmp", "a/b"], "NAME must be one folder name"),
			(["wayland", "sync", "/tmp", ".hidden"], "NAME must be one folder name"),
			(["wayland", "test"], "test NAME"),
			(["wayland", "test", "../bad"], "NAME must be one folder name"),
			(["wayland", "shot"], "shot FILE.png"),
			(["wayland", "input"], "input STEPS"),
			(["win", "create"], "create builds a Linux guest"),
			(["wayland", "create", "extra"], "create takes no extra arguments"),
			(["ghost", "keep", "1h"], "first argument is"),
			(["wayland", "keep", "0h"], "keep DURATION"),
			(["wayland", "keep", "bad"], "keep DURATION"),
		]
		for args, expected in cases:
			with self.subTest(args=args):
				res = self.env.run(*args)
				self.assertNotEqual(res.returncode, 0)
				self.assertIn(expected, res.stderr)

	def test_verify_image_against_published_checksums(self) -> None:
		img = self.env.root / "disk.img"
		img.write_bytes(b"image")
		good256, good512 = hashlib.sha256(b"image").hexdigest(), hashlib.sha512(b"image").hexdigest()
		bad = "0" * 64
		cases = [
			(f"{bad}  other.img\n{good256} *disk.img", 0),  # Ubuntu
			(f"{bad}  other.img\n{good512}  disk.img", 0),  # Debian
			(good512, 0),  # Alpine: only the hash
			(good256.upper(), 0),
			(f"{good256}  other.img\n{bad}  disk.img", 1),
			(f"{good256}  other.img", 1),
			(bad, 1),
			("<html>not found</html>", 1),
			("", 1),
		]
		for sums, code in cases:
			with self.subTest(sums=sums):
				res = self.env.eval_bash(f"verify_image '{img}' disk.img '{sums}'")
				self.assertEqual(res.returncode, code, res.stderr)

	def test_remote_forwarding_commands(self) -> None:
		self.env.config_file.write_text(
			"\n".join(
				[
					"local-host = other-host-that-is-not-here",
					"remote-host = tester@vm-box",
					"remote-proxy = tailscale nc %h %p",
					"remote-ssh-opts = -p 2222",
					"remote-bin = /opt/bin/vmlab",
					"remote-stage = .cache/vmlab/stage",
				]
			)
			+ "\n",
			encoding="utf-8",
		)
		self.env.add_stub(
			"ssh",
			"""#!/usr/bin/env bash
printf 'ssh:' >> "$VMLAB_CALL_LOG"
printf ' [%s]' "$@" >> "$VMLAB_CALL_LOG"
printf '\\n' >> "$VMLAB_CALL_LOG"
exit 0
""",
		)
		self.env.add_stub(
			"rsync",
			"""#!/usr/bin/env bash
printf 'rsync:' >> "$VMLAB_CALL_LOG"
printf ' [%s]' "$@" >> "$VMLAB_CALL_LOG"
printf '\\n' >> "$VMLAB_CALL_LOG"
exit 0
""",
		)
		self.env.add_stub(
			"scp",
			"""#!/usr/bin/env bash
printf 'scp:' >> "$VMLAB_CALL_LOG"
printf ' [%s]' "$@" >> "$VMLAB_CALL_LOG"
printf '\\n' >> "$VMLAB_CALL_LOG"
touch "${@: -1}"
exit 0
""",
		)

		res = self.env.run("status")
		self.assertEqual(res.returncode, 0)
		log = self.env.log_file.read_text(encoding="utf-8")
		self.assertIn("ProxyCommand=tailscale nc %h %p", log)
		self.assertIn("[-p] [2222]", log)
		self.assertIn("[tester@vm-box]", log)
		self.assertIn("/opt/bin/vmlab 'status'", log)

		# Interactive `vmlab wayland ssh` omits -n on the exec call
		self.env.log_file.unlink()
		res = self.env.run("wayland", "ssh")
		self.assertEqual(res.returncode, 0)
		lines = self.env.log_file.read_text(encoding="utf-8").splitlines()
		self.assertEqual(len(lines), 2)
		self.assertNotIn("[-n]", lines[1])

		# sync stages via rsync before invoking remote vmlab sync
		self.env.log_file.unlink()
		src_dir = self.env.root / "proj"
		src_dir.mkdir()
		res = self.env.run("wayland", "sync", str(src_dir), "demo")
		self.assertEqual(res.returncode, 0)
		log = self.env.log_file.read_text(encoding="utf-8")
		self.assertIn("rsync:", log)
		self.assertIn("[--exclude=.env]", log)
		self.assertIn(f"[{src_dir}/]", log)
		self.assertIn("[tester@vm-box:.cache/vmlab/stage/demo/]", log)
		self.assertIn("/opt/bin/vmlab wayland sync .cache/vmlab/stage/demo demo", log)

		# shot captures remotely, copies back and prints destination path
		self.env.log_file.unlink()
		out_png = self.env.root / "shots" / "out.png"
		res = self.env.run("wayland", "shot", str(out_png))
		self.assertEqual(res.returncode, 0)
		self.assertEqual(res.stdout.strip(), str(out_png))
		self.assertTrue(out_png.exists())
		log = self.env.log_file.read_text(encoding="utf-8")
		self.assertIn("scp:", log)
		self.assertIn("rm -f ", log)

	def test_remote_forwarding_skips_when_on_local_host(self) -> None:
		this_host = socket.gethostname()
		self.env.config_file.write_text(
			f"local-host = {this_host}\nremote-host = tester@vm-box\n",
			encoding="utf-8",
		)
		self.env.add_stub("ssh", "#!/usr/bin/env bash\nexit 99\n")
		res = self.env.run("status")
		self.assertEqual(res.returncode, 0)
		self.assertIn("wayland: shut off", res.stdout)

	def test_install_and_uninstall_script(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			prefix = root / "prefix"
			skill_dir = root / "skills"

			dry = subprocess.run(
				[str(REPO_ROOT / "install.sh"), "--dry-run", "--prefix", str(prefix), "--skill", str(skill_dir)],
				capture_output=True,
				text=True,
				check=False,
			)
			self.assertEqual(dry.returncode, 0)
			self.assertFalse(prefix.exists())

			inst = subprocess.run(
				[str(REPO_ROOT / "install.sh"), "--prefix", str(prefix), "--skill", str(skill_dir)],
				capture_output=True,
				text=True,
				check=False,
			)
			self.assertEqual(inst.returncode, 0)
			self.assertTrue((prefix / "bin" / "vmlab").is_file())
			self.assertTrue((prefix / "share" / "vmlab" / "VERSION").is_file())
			self.assertTrue((prefix / "share" / "vmlab" / "drivers" / "qmp-input.py").is_file())
			self.assertTrue((prefix / "share" / "vmlab" / "drivers" / "qmp_events.py").is_file())
			self.assertTrue((prefix / "share" / "vmlab" / "guest" / "gnome-scale.py").is_file())
			self.assertTrue((prefix / "share" / "vmlab" / "linux" / "wayland.yaml").is_file())
			self.assertTrue((skill_dir / "vm-test" / "SKILL.md").is_file())

			ver = subprocess.run(
				[str(prefix / "bin" / "vmlab"), "--version"],
				env={"PATH": "/usr/bin:/bin", "HOME": str(root), "XDG_DATA_HOME": str(prefix / "share")},
				capture_output=True,
				text=True,
				check=False,
			)
			expected_v = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
			self.assertEqual(ver.returncode, 0)
			self.assertEqual(ver.stdout.strip(), f"vmlab {expected_v}")

			uninst = subprocess.run(
				[str(REPO_ROOT / "install.sh"), "--uninstall", "--prefix", str(prefix), "--skill", str(skill_dir)],
				capture_output=True,
				text=True,
				check=False,
			)
			self.assertEqual(uninst.returncode, 0)
			self.assertFalse((prefix / "bin" / "vmlab").exists())
			self.assertFalse((prefix / "share" / "vmlab").exists())
			self.assertFalse((skill_dir / "vm-test").exists())


if __name__ == "__main__":
	unittest.main()
