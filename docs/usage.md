# Usage

## Commands

`OS` is `win`, `win10`, `mac` or any guest in `linux-vms`. `SSH-OS` is any guest except `win10`.

| Command                                           | Action                                                                |
|---------------------------------------------------|-----------------------------------------------------------------------|
| `vmlab status`                                    | Print each VM's state, idle minutes and active keep                   |
| `vmlab OS start [--gui]`                          | Start headless (waits for SSH) or open a GUI window on the host       |
| `vmlab OS gui`                                    | Start if stopped and open or attach the console viewer                |
| `vmlab OS stop`                                   | Shut the guest down cleanly and clear its keep                        |
| `vmlab all stop [--force]`                        | Shut every running VM down; skips kept VMs unless `--force` is given  |
| `vmlab OS keep DURATION [REASON]`                 | Exempt from idle stop (`90m`, `4h`, `2d`); `keep off` clears the keep |
| `vmlab SSH-OS ssh [CMD...]`                       | Open an interactive shell or run one command                          |
| `vmlab SSH-OS sync DIR NAME`                      | Copy `DIR` into the guest lab folder under `NAME`                     |
| `vmlab SSH-OS test NAME [ARGS]`                   | Run `pytest` in the synced copy with `PYTHONPATH=src`                 |
| `vmlab SSH-OS put SRC... DEST`                    | Copy local files or folders into the guest; DEST as with `cp`         |
| `vmlab SSH-OS get SRC... DEST`                    | Copy from the guest to local DEST (guest paths start at its home)     |
| `vmlab OS shot FILE [--crop WxH+X+Y] [--scale W]` | Save a PNG of the VM screen, then crop and scale                      |
| `vmlab OS input STEPS...`                         | Send USB pointer and keyboard events over QMP                         |
| `vmlab LINUX-OS create`                           | Build or rebuild a Linux guest from its upstream cloud image          |
| `vmlab --version`                                 | Print the `vmlab` version                                             |

## Idle stop and keep

By default, `vmlab` shuts down any VM with no activity for 30 minutes (`idle-min` in config; set `idle-min = off` to disable). Activity includes:

- Any `vmlab` command for that VM other than `status`, `stop` and `keep`.
- An established SSH connection to the guest.
- A connected SPICE or VNC console viewer (for Windows domains, a running `virt-manager`, `virt-viewer` or `remote-viewer`).
- Average QEMU CPU usage above the threshold since the previous minute: 50% of one host core for Linux, 200% for Windows and 400% for macOS.

Work that looks idle by those checks (downloads, detached processes, waiting GUI tests or a VM needed later) needs a keep:

```sh
vmlab wayland keep 4h "GUI test run"
vmlab wayland keep off
```

A keep can be set before the VM starts. When a keep expires or ends, the VM gets a fresh idle window.

One background watcher (`vmlab idle-watch`, locked on `$state_dir/watch.lock`) polls running VMs once per minute and logs idle stops to `$state_dir/idle-stop.log`. Any `vmlab` invocation starts the watcher if a VM is running and none holds the lock. The watcher exits after three consecutive minutes with no running VMs.

## Files and tests

`vmlab SSH-OS sync DIR NAME` archives `DIR` and extracts it cleanly into `<win-lab-dir>\NAME` on Windows or `~/<guest-lab-dir>/NAME` on macOS and Linux. `NAME` must be a single folder name (`[A-Za-z0-9][A-Za-z0-9._-]*`).

Excluded paths: `.git`, `.venv`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.idea`, `.claude`, `.env`, `.env.local` and `.env.*.local`. A test that needs its `.env` file gets it with `put`.

`vmlab SSH-OS test NAME [ARGS]` runs `pytest -p no:cacheprovider` with `PYTHONPATH=src` using the guest's `venv` beside the synced folder.

`vmlab SSH-OS put SRC... DEST` copies local files or folders into the guest with `scp -r`. DEST works as with `cp`: a new name, or an existing directory. `get` copies the other way. Guest paths start at the guest's home. On Windows, write `C:/...`; a backslash is an scp escape. Several sources need an existing directory as DEST. Two sources with the same basename are rejected.

With `remote-host` set, `put` and `get` stage files in `<remote-stage>/xfer-<pid>` on the VM host. That folder is removed when the command ends.

`vmlab OS shot FILE [--crop WxH+X+Y] [--scale W]` writes a PNG of the guest screen. `--crop` uses ImageMagick crop geometry. `--scale` sets the width in pixels and keeps aspect ratio. The options may appear in any order. With `remote-host` set, the VM host applies crop and scale, then `scp` copies the file back.

## GUI input steps

`vmlab OS input` runs steps in order. Coordinates are guest screen pixels (`1280x800` for Windows and `1920x1080` for macOS and Linux by default):

| Step                  | Effect                                                          |
|-----------------------|-----------------------------------------------------------------|
| `move X Y`            | Move the USB tablet pointer to `(X, Y)`                         |
| `click X Y`           | Left-click at `(X, Y)`                                          |
| `dclick X Y`          | Double-click at `(X, Y)`                                        |
| `rclick X Y`          | Right-click at `(X, Y)`                                         |
| `drag X1 Y1 X2 Y2`    | Press left button at `(X1, Y1)`, drag in 20 steps to `(X2, Y2)` |
| `key SPEC`            | Press and release a key or chord, e.g. `ctrl-l`, `cmd-space`    |
| `down KEY` / `up KEY` | Hold or release one key (qcode or alias)                        |
| `wheel N`             | Scroll `N` notches (`+` up, `-` down)                           |
| `type TEXT`           | Type ASCII text as US-layout key events                         |
| `wait SECONDS`        | Pause before the next step                                      |

Key aliases: `win` and `cmd` (`meta_l`), `opt` and `option` (`alt`), `enter` (`ret`), `esc` (`esc`), `space` (`spc`).

## Agent skill

Copy `skills/vm-test/` into your agent's skills directory, or install it with:

```sh
./install.sh --skill
```

## Removal

```sh
./install.sh --uninstall
```

Add `--prefix DIR` or `--skill [DIR]` if you passed them during install. Uninstall keeps your config file, SSH keys and VM disks.
