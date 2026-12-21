# Configuration

`vmlab` runs locally with XDG defaults when no config file exists.

## Config file and precedence

Default config path: `${XDG_CONFIG_HOME:-~/.config}/vmlab/config`. Set `VMLAB_CONFIG` to load a different file.

Each line uses `key = value`. Blank lines and `#` comments are ignored. Leading and trailing spaces around keys and values are trimmed, and matching surrounding single or double quotes are removed. If a key appears more than once, the last value wins. Leading `~/` in path keys expands to `$HOME`.

Precedence, highest first:

1. Environment variable (`VMLAB_*`), even when set to an empty string.
2. Config file entry.
3. Built-in default.

Setting `VMLAB_REMOTE_HOST=""` in the environment overrides a `remote-host` line in the config file and runs locally.

See [examples/config.example](../examples/config.example) for a template.

## Keys

### Paths and general

| Config key       | Environment variable   | Default                       | Purpose                                          |
|------------------|------------------------|-------------------------------|--------------------------------------------------|
| `images-dir`     | `VMLAB_IMAGES_DIR`     | `$XDG_DATA_HOME/vmlab/images` | Directory holding `linux-<name>/` and macOS VMs  |
| `isos-dir`       | `VMLAB_ISOS_DIR`       | `$XDG_DATA_HOME/vmlab/isos`   | Cached cloud images downloaded by `create`       |
| `data-dir`       | `VMLAB_DATA_DIR`       | Auto-detected                 | Directory holding `drivers/`, `linux/`, `guest/` |
| `state-dir`      | `VMLAB_STATE_DIR`      | `$XDG_CACHE_HOME/vmlab`       | Activity stamps, keeps, watcher lock and logs    |
| `ssh-key`        | `VMLAB_SSH_KEY`        | `~/.ssh/vmlab_ed25519`        | SSH private key for guests (`.pub` for `create`) |
| `idle-min`       | `VMLAB_IDLE_MIN`       | `30`                          | Idle minutes before stop, or `off` to disable    |
| `idle-cpu-linux` | `VMLAB_IDLE_CPU_LINUX` | `50`                          | Busy QEMU threshold (% of one host core), Linux  |
| `idle-cpu-win`   | `VMLAB_IDLE_CPU_WIN`   | `200`                         | Busy QEMU threshold (% of one host core), Win    |
| `idle-cpu-mac`   | `VMLAB_IDLE_CPU_MAC`   | `400`                         | Busy QEMU threshold (% of one host core), macOS  |

When `data-dir` is unset, `vmlab` checks its own directory (checkout or unpacked archive), then `$XDG_DATA_HOME/vmlab`, `/usr/local/share/vmlab` and `/usr/share/vmlab`.

### Remote-host forwarding

With `remote-host` set, `vmlab` forwards commands to that SSH target unless `local-host` matches `uname -n` or `VMLAB_NO_REMOTE=1` is set.

| Config key        | Environment variable    | Default              | Purpose                                                          |
|-------------------|-------------------------|----------------------|------------------------------------------------------------------|
| `local-host`      | `VMLAB_LOCAL_HOST`      | (empty)              | Hostname (`uname -n`) of the VM host itself                      |
| `remote-host`     | `VMLAB_REMOTE_HOST`     | (empty)              | SSH target (`user@host` or SSH config alias)                     |
| `remote-proxy`    | `VMLAB_REMOTE_PROXY`    | (empty)              | SSH `ProxyCommand`, e.g. `tailscale nc %h %p`                    |
| `remote-ssh-opts` | `VMLAB_REMOTE_SSH_OPTS` | (empty)              | Extra space-separated SSH flags (e.g. `-p 2222`)                 |
| `remote-bin`      | `VMLAB_REMOTE_BIN`      | `.local/bin/vmlab`   | Path to `vmlab` on the remote host                               |
| `remote-stage`    | `VMLAB_REMOTE_STAGE`    | `.cache/vmlab/stage` | Staging directory on the remote host for `sync`, `put` and `get` |

To share one config file across a VM host and a laptop, set both `local-host` and `remote-host`. On the VM host, `uname -n` matches `local-host` and commands run locally. On any other machine, `vmlab` forwards commands over SSH, stages `sync` directories and `put`/`get` files via `rsync`, and copies `shot` outputs back via `scp`.

### Windows guests (libvirt)

| Config key     | Environment variable | Default          | Purpose                                        |
|----------------|----------------------|------------------|------------------------------------------------|
| `libvirt-uri`  | `VMLAB_LIBVIRT_URI`  | `qemu:///system` | libvirt connection URI                         |
| `win-domain`   | `VMLAB_WIN_DOMAIN`   | `Windows 11`     | libvirt domain name for `win`                  |
| `win10-domain` | `VMLAB_WIN10_DOMAIN` | `Windows 10`     | libvirt domain name for `win10`                |
| `win-user`     | `VMLAB_WIN_USER`     | `Administrator`  | SSH user on `win`                              |
| `win-ssh-port` | `VMLAB_WIN_SSH_PORT` | `22`             | SSH port on `win`                              |
| `win-lab-dir`  | `VMLAB_WIN_LAB_DIR`  | `C:\vmlab`       | Guest directory for `sync` and `test` on `win` |
| `win-screen`   | `VMLAB_WIN_SCREEN`   | `1280x800`       | Guest screen size (`WxH`) for `win` QMP input  |

### macOS guest (quickemu)

| Config key       | Environment variable   | Default                              | Purpose                                         |
|------------------|------------------------|--------------------------------------|-------------------------------------------------|
| `mac-name`       | `VMLAB_MAC_NAME`       | `macos-sequoia`                      | quickemu VM name (sockets and `.spice` stem)    |
| `mac-dir`        | `VMLAB_MAC_DIR`        | `$images_dir/$mac_name`              | quickemu VM directory                           |
| `mac-conf`       | `VMLAB_MAC_CONF`       | `$(dirname $mac_dir)/$mac_name.conf` | quickemu `.conf` file                           |
| `mac-user`       | `VMLAB_MAC_USER`       | `lab`                                | SSH user on `mac`                               |
| `mac-ssh-port`   | `VMLAB_MAC_SSH_PORT`   | `22220`                              | Forwarded SSH port                              |
| `mac-spice-port` | `VMLAB_MAC_SPICE_PORT` | `5930`                               | Fallback SPICE port if `.spice` file is missing |
| `mac-screen`     | `VMLAB_MAC_SCREEN`     | `1920x1080`                          | Guest screen size (`WxH`) for `mac` QMP input   |

### Linux guests

| Config key      | Environment variable  | Default                                               | Purpose                                        |
|-----------------|-----------------------|-------------------------------------------------------|------------------------------------------------|
| `linux-vms`     | `VMLAB_LINUX_VMS`     | `wayland hyprland systemd kde ubuntu cinnamon alpine` | Space- or comma-separated Linux guest list     |
| `linux-user`    | `VMLAB_LINUX_USER`    | `lab`                                                 | SSH user on Linux guests                       |
| `guest-lab-dir` | `VMLAB_GUEST_LAB_DIR` | `lab`                                                 | Relative directory under `~` for `sync`/`test` |
| `linux-screen`  | `VMLAB_LINUX_SCREEN`  | `1920x1080`                                           | Display size (`WxH`) for QEMU and QMP input    |
| `linux-mem`     | `VMLAB_LINUX_MEM`     | (per-guest default)                                   | Global RAM override for all Linux guests       |
| `linux-cpus`    | `VMLAB_LINUX_CPUS`    | (per-guest default)                                   | Global vCPU override for all Linux guests      |
| `linux-disk`    | `VMLAB_LINUX_DISK`    | (per-guest default)                                   | Global disk size override for `create`         |

Per-guest overrides take precedence over global Linux overrides. Replace `<name>` with the guest name, and for environment variables uppercase it with `-` replaced by `_`:

- Full spec: `vm-<name> = SSH_PORT SPICE_PORT MEM CPUS VIDEO DISK` (`VMLAB_VM_<NAME>`)
- Single fields: `vm-<name>-ssh-port`, `vm-<name>-spice-port`, `vm-<name>-mem`, `vm-<name>-cpus`, `vm-<name>-video` (`gl` or `nogl`), `vm-<name>-disk`, `vm-<name>-image-url` (for custom guests).

### Guest isolation (Linux guests, `net` also for macOS)

Read at each guest start. A running guest keeps the settings it started with. Windows guests use their libvirt network: `vmlab` does not isolate them.

| Config key         | Environment variable     | Default | Purpose                                           |
|--------------------|--------------------------|---------|---------------------------------------------------|
| `net`              | `VMLAB_NET`              | `user`  | `user` (QEMU SLIRP) or `passt` (isolated IPv4)    |
| `passt-if4`        | `VMLAB_PASST_IF4`        | Auto    | Outbound IPv4 interface for `passt`               |
| `passt-dns`        | `VMLAB_PASST_DNS`        | Auto    | IPv4 DNS server for `passt`                       |
| `console-password` | `VMLAB_CONSOLE_PASSWORD` | `off`   | `on` sets a random SPICE and VNC secret per start |

With `net = user`, QEMU user networking maps gateway `10.0.2.2` to the host's `127.0.0.1`, so a guest can reach host loopback services. With `net = passt`, `vmlab` starts QEMU with `passt`, disables host loopback mapping and IPv6, and binds outbound sockets to the host's IPv4 LAN interface. The guest keeps internet access and can still reach other devices on the LAN. macOS also needs one change in its quickemu `.conf`, see [guests](guests.md#macos). DNS is detected from `passt-dns`, NetworkManager (`nmcli`), `resolvectl` or `/etc/resolv.conf` (skipping loopback and `100.64.0.0/10` addresses).

With `console-password = on`, each start writes a fresh mode-`0600` secret file (`console.secret`) inside the guest folder. `gui` passes it to `spicy` and `shot` feeds it to `gvnccapture` over a pseudo-terminal.
