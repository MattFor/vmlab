# VMLab

[![CI](https://github.com/MattFor/vmlab/actions/workflows/ci.yml/badge.svg)](https://github.com/MattFor/vmlab/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/MattFor/vmlab)](https://github.com/MattFor/vmlab/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![|](https://img.shields.io/badge/-6e7681?style=flat)
[![Discord](https://img.shields.io/badge/Discord-5865F2?logo=discord&logoColor=white)](https://discord.gg/T2yNra8A9x)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-FF5E5B?logo=kofi&logoColor=white)](https://ko-fi.com/mattfor)

Manage local or remote QEMU and libvirt test VMs for Windows, macOS and Linux from one CLI.

![vmlab status, sync and test in a terminal, and screenshots that vmlab took of a macOS, a Windows 10 and an Ubuntu guest](docs/images/showcase.png)

## Features

- Start, stop, inspect, screenshot and drive Windows, macOS and Linux guests with one command set.
- Sync a working tree into a guest without `.git`, virtual environments or caches, copy files with `put` and `get`, then run `pytest` over SSH.
- Build seven Linux test guests from upstream cloud images with cloud-init: Fedora GNOME, Arch Hyprland, headless Debian, openSUSE KDE, Ubuntu LTS GNOME, Debian Cinnamon and Alpine sway.
- Shut idle VMs down automatically after a configurable timeout, with `keep` exemptions for long jobs.
- Forward every command over SSH to a dedicated VM host, or run locally with XDG defaults and no config file.
- Isolate Linux guests with `passt` networking and per-start SPICE and VNC console passwords.

## Requirements

- Linux host with Bash, Python, QEMU/KVM (`qemu-system-x86_64`, `qemu-img`), `ssh`, `scp`, `rsync`, `curl`, `jq`, `ss`, `flock` and `mkisofs` (or `genisoimage`/`xorrisofs`).
- Optional per guest type: `libvirt` (`virsh`, `virt-manager`) for Windows, `quickemu` for macOS, `spicy` for GUI windows, `gvnccapture` and ImageMagick (`magick`) for screenshots, `passt` for isolated Linux networking.

## Install

```sh
git clone https://github.com/MattFor/vmlab
cd vmlab
./install.sh
```

Pass `--skill` to also copy the agent skill into `~/.claude/skills/vm-test`, or `--prefix DIR` for another prefix. Release archives on the [releases page](https://github.com/MattFor/vmlab/releases/latest) contain the same `install.sh`.

## Usage

```sh
vmlab status                              # list running state, idle minutes and active keeps
vmlab wayland create                      # build the Fedora GNOME guest from its cloud image
vmlab wayland start                       # boot headless and wait for SSH
vmlab wayland sync . my-project           # copy the current folder into ~/lab/my-project
vmlab wayland put ./app lab/app           # copy files or folders in; DEST works as with cp
vmlab wayland get lab/out.log .           # copy files back from the guest
vmlab wayland shot /tmp/s.png --scale 800 # capture the guest screen, then scale to 800 px
vmlab wayland stop                        # shut the guest down cleanly
```

`vmlab NAME test PROJECT` runs pytest in the guest. `vmlab NAME keep 2h "reason"` pauses idle stop. Full reference: [usage](docs/usage.md), [configuration](docs/configuration.md), [guest setup](docs/guests.md) and the [vm-test agent skill](skills/vm-test/SKILL.md).

## Contributing

Issues and pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT, see [LICENSE](LICENSE). By [MattFor](https://github.com/MattFor).
