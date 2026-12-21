"""Tests for put, get and shot options, local and forwarded; no VM is started."""

from __future__ import annotations

import re
import unittest

from helpers import VmlabEnv

LOG_STUB = """#!/usr/bin/env bash
printf '{name}:' >> "$VMLAB_CALL_LOG"
printf ' [%s]' "$@" >> "$VMLAB_CALL_LOG"
printf '\\n' >> "$VMLAB_CALL_LOG"
{extra}
exit 0
"""


def log_stub(name: str, extra: str = "") -> str:
	return LOG_STUB.format(name=name, extra=extra)


class TransferArgumentTests(unittest.TestCase):
	def setUp(self) -> None:
		self.env = VmlabEnv()
		self.addCleanup(self.env.cleanup)

	def test_argument_errors(self) -> None:
		a = self.env.root / "a.txt"
		a.write_text("a", encoding="utf-8")
		other = self.env.root / "other"
		other.mkdir()
		(other / "a.txt").write_text("b", encoding="utf-8")
		cases = [
			(["wayland", "put"], "put SRC... DEST"),
			(["wayland", "put", str(a)], "put SRC... DEST"),
			(["wayland", "get", "x"], "get SRC... DEST"),
			(["wayland", "put", str(self.env.root / "missing"), "dest"], "missing: no such file or folder"),
			(["wayland", "put", str(a), str(other / "a.txt"), "dest"], "two sources are named a.txt"),
			(["wayland", "put", f"{other}/", str(other), "dest"], "two sources are named other"),
			(["wayland", "get", "x", "y", str(self.env.root / "nodir")], "no such folder (several sources need one)"),
			(["wayland", "shot", "a.png", "b.png"], "shot takes one FILE"),
			(["wayland", "shot", "--crop", "100x50+0+0"], "shot FILE.png [--crop WxH+X+Y] [--scale W]"),
			(["wayland", "shot", "a.png", "--crop"], "--crop WxH+X+Y"),
			(["wayland", "shot", "a.png", "--crop", "100x50"], "--crop WxH+X+Y"),
			(["wayland", "shot", "a.png", "--scale", "wide"], "--scale W"),
			(["wayland", "shot", "a.png", "--scale", "0"], "--scale W"),
			(["wayland", "shot", "a.png", "--scale"], "--scale W"),
		]
		for args, expected in cases:
			with self.subTest(args=args):
				res = self.env.run(*args)
				self.assertNotEqual(res.returncode, 0)
				self.assertIn(expected, res.stderr)

	def test_scp_path_converts_windows_backslashes(self) -> None:
		res = self.env.eval_bash(
			r"scp_path win lab@192.0.2.10 'C:\Users\lab\out.txt';"
			r"scp_path wayland lab@localhost 'dir\name';"
			r"scp_path mac lab@localhost 'Desktop/a b.txt'"
		)
		self.assertEqual(res.returncode, 0, res.stderr)
		self.assertEqual(
			res.stdout.splitlines(),
			["lab@192.0.2.10:C:/Users/lab/out.txt", "lab@localhost:dir\\name", "lab@localhost:Desktop/a b.txt"],
		)

	def test_sync_leaves_secrets_and_caches_out(self) -> None:
		proj = self.env.root / "proj"
		for name in [".env", ".env.example", ".env.local", ".env.test.local", "app/.env", "app/main.py", ".venv/x"]:
			file = proj / name
			file.parent.mkdir(parents=True, exist_ok=True)
			file.touch()
		res = self.env.eval_bash(f'tar -C "{proj}" "${{excludes[@]}}" -cf - . | tar -t | grep -v "/$" | sort')
		self.assertEqual(res.stdout.splitlines(), ["./.env.example", "./app/main.py"])

	def test_local_path_with_a_colon_is_no_host(self) -> None:
		res = self.env.eval_bash("local_path 21:30.png; local_path /tmp/a:b; local_path -x")
		self.assertEqual(res.stdout.splitlines(), ["./21:30.png", "/tmp/a:b", "./-x"])

	def test_parse_shot_args_takes_options_in_any_order(self) -> None:
		show = 'echo "$shot_file|$shot_crop|$shot_scale"'
		cases = [
			("parse_shot_args out.png", "out.png||"),
			("parse_shot_args out.png --crop 640x480+10+20", "out.png|640x480+10+20|"),
			("parse_shot_args --scale 800 out.png", "out.png||800"),
			("parse_shot_args --crop 1x2+3+4 --scale 99 'my shot.png'", "my shot.png|1x2+3+4|99"),
		]
		for call, expected in cases:
			with self.subTest(call=call):
				res = self.env.eval_bash(f"{call}; {show}")
				self.assertEqual(res.returncode, 0, res.stderr)
				self.assertEqual(res.stdout.strip(), expected)


class LocalTransferTests(unittest.TestCase):
	def setUp(self) -> None:
		self.env = VmlabEnv()
		self.addCleanup(self.env.cleanup)
		# Every Linux guest counts as running; pgrep prints no PID, so no /proc lookup happens.
		self.env.add_stub("pgrep", "#!/usr/bin/env bash\nexit 0\n")
		self.env.add_stub("scp", log_stub("scp"))

	def calls(self, name: str) -> list[str]:
		return [line for line in self.env.log_file.read_text(encoding="utf-8").splitlines() if line.startswith(name)]

	def test_put_copies_to_the_guest(self) -> None:
		a = self.env.root / "a.txt"
		a.write_text("a", encoding="utf-8")
		res = self.env.run("wayland", "put", str(a), "lab/in/")
		self.assertEqual(res.returncode, 0, res.stderr)
		self.assertEqual(res.stdout.strip(), "copied 1 item(s) to wayland:lab/in/")
		(scp,) = self.calls("scp:")
		self.assertIn("[-rq]", scp)
		self.assertIn("[-P] [22221]", scp)
		self.assertTrue(scp.endswith(f"[{a}] [lab@localhost:lab/in/]"))

	def test_get_from_windows_uses_forward_slashes(self) -> None:
		self.env.add_stub(
			"virsh",
			"""#!/usr/bin/env bash
case "${3:-}" in
    domifaddr) echo " vnet0  52:54:00:00:00:01  ipv4  192.0.2.10/24" ;;
esac
exit 0
""",
		)
		dest = self.env.root / "out"
		dest.mkdir()
		res = self.env.run("win", "get", r"C:\Users\Administrator\a.log", "Desktop/b.log", str(dest))
		self.assertEqual(res.returncode, 0, res.stderr)
		self.assertEqual(res.stdout.strip(), f"copied 2 item(s) from win to {dest}")
		(scp,) = self.calls("scp:")
		self.assertIn("[-P] [22]", scp)
		self.assertTrue(
			scp.endswith(
				f"[Administrator@192.0.2.10:C:/Users/Administrator/a.log] "
				f"[Administrator@192.0.2.10:Desktop/b.log] [{dest}]"
			),
			scp,
		)

	def test_shot_crops_then_scales(self) -> None:
		self.env.add_stub("gvnccapture", '#!/usr/bin/env bash\ntouch "$2"\n')
		self.env.add_stub("magick", log_stub("magick"))
		out = self.env.root / "shot.png"
		res = self.env.run("wayland", "shot", str(out), "--scale", "640", "--crop", "800x600+10+20")
		self.assertEqual(res.returncode, 0, res.stderr)
		self.assertEqual(res.stdout.strip(), str(out))
		(magick,) = self.calls("magick:")
		self.assertEqual(magick, f"magick: [{out}] [-crop] [800x600+10+20] [+repage] [-resize] [640x] [{out}]")

	def test_shot_without_options_skips_imagemagick(self) -> None:
		self.env.add_stub("gvnccapture", '#!/usr/bin/env bash\ntouch "$2"\n')
		self.env.add_stub("magick", log_stub("magick"))
		out = self.env.root / "plain.png"
		res = self.env.run("wayland", "shot", str(out))
		self.assertEqual(res.returncode, 0, res.stderr)
		self.assertEqual(res.stdout.strip(), str(out))
		self.assertEqual(self.calls("magick:"), [])


class RemoteTransferTests(unittest.TestCase):
	def setUp(self) -> None:
		self.env = VmlabEnv()
		self.addCleanup(self.env.cleanup)
		self.env.config_file.write_text(
			"local-host = other-host-that-is-not-here\n"
			"remote-host = tester@vm-box\n"
			"remote-ssh-opts = -p 2222\n"
			"remote-bin = /opt/bin/vmlab\n",
			encoding="utf-8",
		)
		self.env.add_stub("ssh", log_stub("ssh"))
		self.env.add_stub("rsync", log_stub("rsync"))
		self.env.add_stub("scp", log_stub("scp", 'touch "${@: -1}"'))

	def lines(self) -> list[str]:
		return self.env.log_file.read_text(encoding="utf-8").splitlines()

	def test_bad_arguments_fail_before_any_connection(self) -> None:
		res = self.env.run("wayland", "put", "only-one")
		self.assertNotEqual(res.returncode, 0)
		self.assertIn("put SRC... DEST", res.stderr)
		res = self.env.run("wayland", "shot", "a.png", "--crop", "bad")
		self.assertNotEqual(res.returncode, 0)
		self.assertFalse(self.env.log_file.exists())

	def test_shot_passes_options_and_scp_uses_capital_p(self) -> None:
		out = self.env.root / "shots" / "s.png"
		res = self.env.run("wayland", "shot", str(out), "--crop", "100x50+1+2", "--scale", "320")
		self.assertEqual(res.returncode, 0, res.stderr)
		self.assertEqual(res.stdout.strip(), str(out))
		self.assertTrue(out.exists())
		log = "\n".join(self.lines())
		self.assertRegex(
			log,
			r"/opt/bin/vmlab wayland shot '\.cache/vmlab/stage/\.shot-\d+\.png' '--crop' '100x50\+1\+2' '--scale' '320'",
		)
		scp = next(line for line in self.lines() if line.startswith("scp:"))
		self.assertIn("[-P] [2222]", scp)
		self.assertNotIn("[-p]", scp)

	def test_put_stages_on_the_remote_host_and_cleans_up(self) -> None:
		a = self.env.root / "a.txt"
		a.write_text("a", encoding="utf-8")
		folder = self.env.root / "build"
		folder.mkdir()
		res = self.env.run("wayland", "put", str(a), f"{folder}/", "lab/dest")
		self.assertEqual(res.returncode, 0, res.stderr)
		lines = self.lines()
		rsync = next(line for line in lines if line.startswith("rsync:"))
		match = re.search(r"\[tester@vm-box:(\.cache/vmlab/stage/xfer-\d+)/\]", rsync)
		assert match is not None, rsync
		stage = match.group(1)
		self.assertIn(f"[--] [{a}] [{folder}] [tester@vm-box:{stage}/]", rsync)
		log = "\n".join(lines)
		self.assertIn(f"/opt/bin/vmlab wayland put '{stage}/a.txt' '{stage}/build' 'lab/dest'", log)
		self.assertTrue(lines[-1].startswith("ssh:"))
		self.assertTrue(lines[-1].endswith(f"[rm -rf {stage}]"), lines[-1])

	def test_get_single_windows_file_to_a_new_name(self) -> None:
		dest = self.env.root / "copy.log"
		res = self.env.run("win", "get", r"C:\Temp\run.log", str(dest))
		self.assertEqual(res.returncode, 0, res.stderr)
		self.assertEqual(res.stdout.strip(), f"copied 1 item(s) from win to {dest}")
		self.assertTrue(dest.exists())
		lines = self.lines()
		scp = next(line for line in lines if line.startswith("scp:"))
		self.assertRegex(
			scp, r"\[tester@vm-box:\.cache/vmlab/stage/xfer-\d+/run\.log\] \[" + re.escape(str(dest)) + r"\]$"
		)
		self.assertIn("rm -rf .cache/vmlab/stage/xfer-", lines[-1])

	def test_get_into_a_folder_copies_everything(self) -> None:
		dest = self.env.root / "out"
		dest.mkdir()
		res = self.env.run("wayland", "get", "a.txt", "b.txt", str(dest))
		self.assertEqual(res.returncode, 0, res.stderr)
		scp = next(line for line in self.lines() if line.startswith("scp:"))
		self.assertRegex(scp, r"\[tester@vm-box:\.cache/vmlab/stage/xfer-\d+/\*\] \[" + re.escape(f"{dest}/") + r"\]$")


if __name__ == "__main__":
	unittest.main()
