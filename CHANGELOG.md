# Changelog

All notable changes to VMLab are documented in this file.

## [Unreleased]

### Added

- `net=passt` now also isolates the macOS guest. Its quickemu `.conf` needs `${VMLAB_MAC_NET:-}` in `extra_args`, see the guest docs.
- `create` checks each cloud image against the distribution's published checksum and refuses one that does not match.

### Changed

- `sync` leaves out `.env`, `.env.local` and `.env.*.local`, which often hold secrets. Copy one with `put` when a test needs it.

### Fixed

- The viewer that `gui` opens no longer shares your Public folder, on some systems the whole home folder, with the guest.
- `put` takes local file names with a colon.
- Another program that only names `virt-manager` in its arguments no longer keeps a Windows VM from its idle stop.

## [1.1.0] - 03:52 CET 20-12-2026

### Added

- `put SRC... DEST` and `get SRC... DEST` copy files and folders between the host and a guest (`scp -r`; DEST as with `cp`). Guest paths start at its home. Windows paths may use `/`.
- `shot FILE [--crop WxH+X+Y] [--scale W]` crops and scales the screenshot after capture. Options work in any order.

## [1.0.1] - 02:03 CET 20-12-2026

### Fixed

- An install with `--prefix` now finds its data files, so `vmlab --version` and the Linux guest templates work from it.

## [1.0.0] - 02:00 CET 20-12-2026

### Added

- `vmlab` CLI to start, stop, keep, screenshot, drive over QMP, sync into and run tests on Windows, macOS and Linux VMs.
- Automatic idle stop after a configurable timeout (default 30 minutes) with per-VM `keep` exemptions and activity detection (commands, SSH, console viewers, QEMU CPU).
- Seven cloud-init Linux guest templates built with `vmlab NAME create`: Fedora GNOME (`wayland`), Arch Hyprland (`hyprland`), headless Debian (`systemd`), openSUSE KDE (`kde`), Ubuntu LTS GNOME (`ubuntu`), Debian Cinnamon (`cinnamon`) and Alpine sway (`alpine`).
- Optional Linux guest network isolation via `passt` (`net=passt`) and per-start SPICE/VNC secrets (`console-password=on`).
- Configuration via `${XDG_CONFIG_HOME:-~/.config}/vmlab/config` and `VMLAB_*` environment variables, including optional SSH remote-host forwarding.
- QMP and HMP helper scripts (`drivers/qmp-input.py`, `drivers/win-input.py`, `drivers/mac-monitor.py`), GNOME HiDPI helper (`guest/gnome-scale.py`) and agent skill (`skills/vm-test/SKILL.md`).

[1.1.0]: https://github.com/MattFor/vmlab/releases/tag/v1.1.0
[1.0.1]: https://github.com/MattFor/vmlab/releases/tag/v1.0.1
[1.0.0]: https://github.com/MattFor/vmlab/releases/tag/v1.0.0
