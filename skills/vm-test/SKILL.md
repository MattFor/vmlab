---
name: vm-test
description: "Test a project on Windows 11, macOS or Linux (GNOME on Fedora or Ubuntu LTS, KDE Plasma, Cinnamon on X11, Hyprland, sway on Alpine musl, headless systemd) in local or remote test VMs with vmlab: start, sync or put/get files, run tests, take screenshots, drive GUI input, keep a VM up and stop it when done. Use for cross-platform checks, desktop environment bugs, path or shell differences, installers, packages and service units."
---

# VM test

`vmlab` drives test VMs locally or over SSH on a configured VM host. Run `vmlab -h` for the command summary.

| Name       | Guest                    | Covers                                       |
|------------|--------------------------|----------------------------------------------|
| `win`      | Windows 11               | Windows desktop and PowerShell               |
| `win10`    | Windows 10 (no SSH)      | Older Windows, GUI only                      |
| `mac`      | macOS                    | macOS desktop and zsh                        |
| `wayland`  | Fedora, GNOME on Wayland | Wayland apps, GNOME, Xwayland, systemd       |
| `ubuntu`   | Ubuntu LTS, GNOME        | Common desktop baseline, older GTK 4, `.deb` |
| `kde`      | openSUSE Tumbleweed, KDE | KDE Plasma on Wayland, Qt portals, `.rpm`    |
| `cinnamon` | Debian stable, Cinnamon  | X11 with Muffin                              |
| `hyprland` | Arch Linux, Hyprland     | wlroots-style compositor protocols, systemd  |
| `alpine`   | Alpine, sway             | musl libc, OpenRC, no systemd or logind      |
| `systemd`  | Headless Debian stable   | systemd units and services, Debian servers   |

Guest setup, screen sizes and configuration keys are in `docs/guests.md` and `docs/configuration.md`.

## Guest traps

- macOS has no GNU `timeout`. Use `perl -e 'alarm shift; exec @ARGV' SECS CMD` when a timeout is needed.
- `vmlab win ssh` runs PowerShell 5.1. Quote for PowerShell (`'...'` is literal, `$env:PATH`, `;` instead of `&&`).
- Limit concurrent big guests (`mac`, `win`, `win10`) to what host memory allows.

To check a GUI app on every Linux desktop, take the guests two at a time and stop each when done. HiDPI scale commands for each desktop are in `docs/guests.md`.

## Idle stop

`vmlab` stops any VM after 30 idle minutes (or the configured `idle-min` value). Activity includes a `vmlab` command for that VM (except `status`), an open SSH session, a connected console viewer or a busy QEMU process.

A long `vmlab NAME ssh` call keeps the VM up while it runs. For work that looks idle by that measure (a download, a detached process, a waiting GUI test or a VM needed later), set a keep first:

```sh
vmlab NAME keep 4h "reason"
```

`vmlab status` shows idle minutes and keeps. The idle-stop log is `${XDG_CACHE_HOME:-~/.cache}/vmlab/idle-stop.log` on the VM host. If a VM disappears mid-task, start it again.

## Steps

1. Run `vmlab status` and note which VMs are already running. Leave those running when you finish, and do not stop a VM with an active keep unless asked.
2. Start the target VM headless with `vmlab NAME start`. It waits for SSH on SSH-capable guests. If `win` or `win10` reports that libvirt is off, start `libvirtd` on the VM host. Use `vmlab NAME gui` when a visible window is needed on the host display.
3. Copy the project into the guest with `vmlab NAME sync DIR PROJECT`. This excludes `.git`, `.venv`, `.env` and cache folders. Single files and build output go with `vmlab NAME put SRC... DEST` and come back with `vmlab NAME get SRC... DEST` (DEST as with cp). Do not type `scp` by hand.
4. Run checks with `vmlab NAME test PROJECT [ARGS]` for pytest, or `vmlab NAME ssh 'CMD'` for any command. On Linux guests, commands inherit the desktop session environment so GUI apps open on the guest screen. Use `vmlab NAME input` and `vmlab NAME shot FILE` for installers or dialogs without a CLI, and inspect every screenshot you take. `shot FILE --crop WxH+X+Y --scale W` cuts and shrinks it in one step.
5. Edit code on the host, sync again and re-run until the check passes on each requested platform.
6. Stop every VM you started with `vmlab NAME stop`. That also clears its keep. Rely on `stop`, not on the idle timeout.

Finish only when each requested platform check passes (or the failure is explained) and the set of running VMs matches step 1.
