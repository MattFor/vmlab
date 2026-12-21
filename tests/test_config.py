"""Tests for vmlab config file parsing, XDG defaults, overrides and network options."""

from __future__ import annotations

import unittest

from helpers import VMLAB_BIN, VmlabEnv


class ConfigTests(unittest.TestCase):
	def setUp(self) -> None:
		self.env = VmlabEnv()
		self.addCleanup(self.env.cleanup)

	def test_defaults_with_no_config(self) -> None:
		res = self.env.eval_bash(
			'printf "%s\\n" "$images_dir" "$isos_dir" "$state" "$key" "$idle_min" '
			'"$domain_win" "$domain_win10" "$win_lab_dir" "$mac_name" "$mac_ssh_port" '
			'"$(linux_spec wayland)" "$(linux_spec alpine)" "$(should_forward_remote && echo remote || echo local)"'
		)
		self.assertEqual(res.returncode, 0)
		lines = res.stdout.splitlines()
		self.assertEqual(lines[0], str(self.env.data_dir / "images"))
		self.assertEqual(lines[1], str(self.env.data_dir / "isos"))
		self.assertEqual(lines[2], str(self.env.state_dir))
		self.assertEqual(lines[3], str(self.env.home_dir / ".ssh" / "vmlab_ed25519"))
		self.assertEqual(lines[4], "30")
		self.assertEqual(lines[5], "Windows 11")
		self.assertEqual(lines[6], "Windows 10")
		self.assertEqual(lines[7], r"C:\vmlab")
		self.assertEqual(lines[8], "macos-sequoia")
		self.assertEqual(lines[9], "22220")
		self.assertEqual(lines[10], "22221 5931 8G 8 gl 40G")
		self.assertEqual(lines[11], "22227 5937 4G 4 gl 20G")
		self.assertEqual(lines[12], "local")

	def test_config_parsing_quotes_comments_tilde_and_last_wins(self) -> None:
		self.env.config_file.write_text(
			"""
# Comment line
images-dir = ~/my-vms/images
win-domain = "Windows 11 Pro"
win-lab-dir = 'D:\\test-lab'
idle-min = 15
idle-min = 45
remote-proxy = tailscale nc %h %p
""",
			encoding="utf-8",
		)
		res = self.env.eval_bash(
			'printf "%s\\n" "$images_dir" "$domain_win" "$win_lab_dir" "$idle_min" "$(cfg remote-proxy "" "")"'
		)
		self.assertEqual(res.returncode, 0)
		lines = res.stdout.splitlines()
		self.assertEqual(lines[0], str(self.env.home_dir / "my-vms" / "images"))
		self.assertEqual(lines[1], "Windows 11 Pro")
		self.assertEqual(lines[2], r"D:\test-lab")
		self.assertEqual(lines[3], "45")
		self.assertEqual(lines[4], "tailscale nc %h %p")

	def test_env_overrides_config_including_empty_value(self) -> None:
		self.env.config_file.write_text(
			"remote-host = user@box\nidle-min = 20\nwin-domain = Custom Win\n",
			encoding="utf-8",
		)
		res = self.env.eval_bash(
			'printf "%s\\n" "$idle_min" "$domain_win" "$(should_forward_remote && echo remote || echo local)"',
			extra_env={"VMLAB_IDLE_MIN": "10", "VMLAB_WIN_DOMAIN": "Env Win", "VMLAB_REMOTE_HOST": ""},
		)
		self.assertEqual(res.returncode, 0)
		self.assertEqual(res.stdout.splitlines(), ["10", "Env Win", "local"])

	def test_linux_spec_global_and_per_guest_overrides(self) -> None:
		self.env.config_file.write_text(
			"""
linux-vms = wayland, custom-box
linux-mem = 4G
linux-cpus = 4
vm-wayland-mem = 12G
vm-wayland-video = nogl
vm-custom-box = 22240 5950 6G 6 gl 30G
vm-custom-box-disk = 50G
""",
			encoding="utf-8",
		)
		res = self.env.eval_bash(
			'printf "%s\\n" "$(linux_spec wayland)" "$(linux_spec custom-box)" "$(linux_vnc custom-box)" '
			'"$(linux_spec kde && echo yes || echo no)"',
			extra_env={"VMLAB_VM_CUSTOM_BOX_CPUS": "2"},
		)
		self.assertEqual(res.returncode, 0)
		lines = res.stdout.splitlines()
		self.assertEqual(lines[0], "22221 5931 12G 4 nogl 40G")
		self.assertEqual(lines[1], "22240 5950 4G 2 gl 50G")
		self.assertEqual(lines[2], "60")
		self.assertEqual(lines[3], "no")

	def test_linux_net_user_and_passt(self) -> None:
		res = self.env.eval_bash("linux_net 22221")
		self.assertEqual(res.returncode, 0)
		self.assertEqual(res.stdout.strip(), "user,id=net0,hostfwd=tcp:127.0.0.1:22221-:22")

		passt_path = self.env.add_stub("passt", "#!/usr/bin/env bash\nexit 0\n")
		self.env.config_file.write_text(
			"net = passt\npasst-if4 = eth0\npasst-dns = 192.0.2.53\n",
			encoding="utf-8",
		)
		res = self.env.eval_bash("linux_net 22221")
		self.assertEqual(res.returncode, 0)
		self.assertEqual(
			res.stdout.strip(),
			f"passt,id=net0,path={passt_path},ipv6=off,map-host-loopback=none,"
			"map-guest-addr=none,outbound-if4=eth0,dns=192.0.2.53,search=none,tcp-ports=127.0.0.1/22221:22",
		)

		self.env.config_file.write_text("net = bridge\n", encoding="utf-8")
		bad = self.env.eval_bash("linux_net 22221")
		self.assertNotEqual(bad.returncode, 0)
		self.assertIn("must be passt or user", bad.stderr)

	def test_viewer_shares_only_an_empty_folder(self) -> None:
		res = self.env.eval_bash("open_spicy vmlab-kde 5934 --password 'a b'")
		self.assertEqual(res.returncode, 0, res.stderr)
		empty = self.env.state_dir / "no-share"
		self.assertEqual(
			self.env.log_file.read_text(encoding="utf-8"),
			f"setsid -f spicy --title vmlab-kde --port 5934 --spice-shared-dir {empty} --password a b\n",
		)
		self.assertEqual(empty.stat().st_mode & 0o777, 0o500)
		# every spicy start goes through it
		self.assertEqual(VMLAB_BIN.read_text(encoding="utf-8").count("setsid -f spicy"), 1)

	def test_mac_starts_on_passt_or_not_at_all(self) -> None:
		self.env.add_stub("passt", "#!/usr/bin/env bash\nexit 0\n")
		self.env.add_stub("quickemu", "#!/usr/bin/env bash\nexit 0\n")
		self.env.add_stub("setsid", '#!/usr/bin/env bash\nprintf "%s|%s\\n" "$*" "${VMLAB_MAC_NET-}"\n')
		conf = self.env.root / "macos-sequoia.conf"
		log = self.env.root / "mac" / "vmlab-start.log"
		settings = f"mac-conf = {conf}\nmac-dir = {log.parent}\npasst-if4 = eth0\npasst-dns = 192.0.2.53\n"

		conf.write_text('extra_args="-qmp x"\n', encoding="utf-8")
		self.env.config_file.write_text(settings, encoding="utf-8")
		res = self.env.eval_bash("launch_mac_headless")
		self.assertEqual(res.returncode, 0, res.stderr)
		self.assertEqual(log.read_text(encoding="utf-8"), "-f quickemu --vm macos-sequoia.conf --display none|\n")

		self.env.config_file.write_text(settings + "net = passt\n", encoding="utf-8")
		log.unlink()
		conf.write_text('# $VMLAB_MAC_NET\nextra_args="-qmp x"\n', encoding="utf-8")
		res = self.env.eval_bash("launch_mac_headless")
		self.assertNotEqual(res.returncode, 0)
		self.assertIn("VMLAB_MAC_NET into extra_args", res.stderr)
		self.assertFalse(log.exists())

		conf.write_text('extra_args="-qmp x ${VMLAB_MAC_NET:-}"\n', encoding="utf-8")
		res = self.env.eval_bash("launch_mac_headless")
		self.assertEqual(res.returncode, 0, res.stderr)
		started = log.read_text(encoding="utf-8")
		self.assertIn("--display none --offline|-device virtio-net-pci,netdev=net0 -netdev passt,", started)
		self.assertIn("map-host-loopback=none", started)
		self.assertIn("tcp-ports=127.0.0.1/22220:22", started)

	def test_invalid_idle_min_rejected(self) -> None:
		res = self.env.run("status", extra_env={"VMLAB_IDLE_MIN": "abc"})
		self.assertNotEqual(res.returncode, 0)
		self.assertIn("idle-min must be a non-negative integer or 'off'", res.stderr)

		ok = self.env.run("status", extra_env={"VMLAB_IDLE_MIN": "off"})
		self.assertEqual(ok.returncode, 0)


if __name__ == "__main__":
	unittest.main()
