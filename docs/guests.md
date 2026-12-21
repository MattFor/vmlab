# Guests

`vmlab` ships no OS images, ISOs, Apple firmware or proprietary files. Create each guest on the VM host using the steps below.

## SSH key

Create the SSH key pair that `vmlab` installs into Linux guests and uses for SSH, `sync`, `put`, `get` and `test`:

```sh
ssh-keygen -t ed25519 -f ~/.ssh/vmlab_ed25519 -N ""
```

Set `ssh-key` in the config file (or `VMLAB_SSH_KEY`) if you keep the key elsewhere.

## Linux guests

Linux guests run under plain `qemu-system-x86_64` (process name `vmlab-<name>`), with all ports bound to `127.0.0.1`. Each guest is built from an upstream cloud image and its cloud-init template in `linux/<name>.yaml`.

| Name       | Distribution and desktop          | Default RAM, vCPU, disk | SSH port | SPICE port | VNC port |
|------------|-----------------------------------|-------------------------|----------|------------|----------|
| `wayland`  | Fedora (latest), GNOME on Wayland | 8G, 8, 40G              | 22221    | 5931       | 5941     |
| `hyprland` | Arch Linux, Hyprland              | 8G, 8, 40G              | 22222    | 5932       | 5942     |
| `systemd`  | Debian stable, headless           | 4G, 4, 20G              | 22223    | 5933       | 5943     |
| `kde`      | openSUSE Tumbleweed, KDE Plasma   | 8G, 8, 40G              | 22224    | 5934       | 5944     |
| `ubuntu`   | Ubuntu LTS (previous LTS), GNOME  | 8G, 8, 40G              | 22225    | 5935       | 5945     |
| `cinnamon` | Debian stable, Cinnamon on X11    | 8G, 8, 40G              | 22226    | 5936       | 5946     |
| `alpine`   | Alpine Linux (musl, OpenRC), sway | 4G, 4, 20G              | 22227    | 5937       | 5947     |

Build or rebuild any Linux guest with:

```sh
vmlab wayland create
```

`create` downloads the cloud image into `isos-dir`, checks it against the distribution's published SHA-256 or SHA-512, resizes a fresh `disk.qcow2` inside `images-dir/linux-<name>/`, builds a `cidata` cloud-init seed ISO (`seed.iso`) with your public key, waits for `cloud-init status --wait`, removes the seed ISO and reboots into the finished guest. A desktop build takes 5 to 15 minutes depending on download speed.

`cloud-init` reports completion even if a `runcmd` command fails. Take a screenshot with `vmlab NAME shot /tmp/check.png` after building a guest to confirm the desktop logged in cleanly.

### Linux desktop details

- All graphical Linux guests render with virgl (`virtio-vga-gl`, `egl-headless`) using the first `/dev/dri/renderD*` node on the host. QMP `screendump` cannot capture virgl frames, so `shot` uses `gvnccapture` over VNC.
- Every `vmlab NAME ssh CMD` call sources `/etc/profile.d/lab-session.sh` so commands receive `WAYLAND_DISPLAY`, `DISPLAY`, `XAUTHORITY` and `DBUS_SESSION_BUS_ADDRESS` (plus `HYPRLAND_INSTANCE_SIGNATURE` on `hyprland` and `SWAYSOCK` on `alpine`).
- Start a GUI process that must outlive the SSH call with `setsid -f` and set a `keep` while it waits.
- `ubuntu` targets the previous supported Ubuntu LTS (read from `changelogs.ubuntu.com/meta-release-lts`) to cover an older GTK 4 baseline alongside Fedora's newest GNOME.
- `alpine` uses musl libc, OpenRC, `udev` (not `mdev`, so libinput finds input devices), `seatd` and `sway` without systemd or logind.
- To test HiDPI scaling inside a running desktop guest:
  - GNOME (`wayland`, `ubuntu`): sync `guest/` into the guest and run `python3 ~/lab/<name>/gnome-scale.py 2`.
  - KDE (`kde`): `kscreen-doctor output.Virtual-1.scale.2`.
  - Hyprland (`hyprland`): `hyprctl keyword monitor ,preferred,auto,2`.
  - sway (`alpine`): `swaymsg output '*' scale 2`.
  - Cinnamon (`cinnamon`): run the app with `GDK_SCALE=2`.

## Windows 11 and Windows 10

Windows guests are libvirt domains under `libvirt-uri` (default `qemu:///system`), named `Windows 11` (`win`) and `Windows 10` (`win10`) by default.

1. Create each domain in `virt-manager` or with `virt-install` using your own official Windows ISO and [virtio-win](https://github.com/virtio-win/virtio-win-pkg-scripts) drivers.
2. Attach a USB tablet (`usb-tablet`) and USB keyboard (`usb-kbd`) so `vmlab win input` can inject pointer and key events through QMP.
3. Set the guest display resolution to `1280x800` (or set `win-screen` in your config to match the guest's actual resolution).
4. Disable screen sleep and lock screens, and enable automatic logon for `win-user` (default `Administrator`).
5. For SSH, `sync` and `test` on `win`:
   - Install Win32-OpenSSH and add `~/.ssh/vmlab_ed25519.pub` to `C:\ProgramData\ssh\administrators_authorized_keys` (for administrators) or `%USERPROFILE%\.ssh\authorized_keys`.
   - To let GUI tests started over SSH appear on the desktop console, launch `sshd` inside the logged-in console session (for example from an `HKCU\...\Run` entry) instead of as a background Windows service.
   - Create `win-lab-dir` (default `C:\vmlab`) and optionally a Python virtual environment at `C:\vmlab\venv` with `pytest` installed for `vmlab win test`.
   - If the Windows guest has no internet access, download Windows wheels on the host with `pip download --only-binary=:all: --platform win_amd64 ...`, copy them into the guest with `vmlab win put wheels C:/vmlab/wheels` and install with `pip install --no-index --find-links`.

`win10` supports `start`, `gui`, `stop`, `shot`, `input` and `keep` without SSH.

## macOS

Apple's macOS software licence allows running macOS in a virtual machine only on Apple-branded hardware. Check the licence terms before creating a macOS guest. On x86_64 hosts, only macOS releases that still support Intel Macs can boot under `qemu-system-x86_64`.

`vmlab` launches macOS headless through [quickemu](https://github.com/quickemu-project/quickemu):

1. Install `quickemu` and follow its upstream documentation (`quickget macos <release>`) to create the VM directory and `.conf` file.
2. Place `<mac-name>.conf` and `<mac-name>/` inside `images-dir` (or set `mac-dir` and `mac-conf` in your config).
3. Add these lines to the `.conf`:

   ```sh
   extra_args="-qmp unix:<mac-name>/<mac-name>-qmp.socket,server,nowait ${VMLAB_MAC_NET:-}"
   public_dir="none"
   ```

   - `vmlab mac input` needs the QMP socket.
   - `VMLAB_MAC_NET` holds the isolated network when `net = passt` is set. Without `net = passt` it is empty and quickemu uses its own network: SSH then listens on every host interface at `mac-ssh-port`, and the guest reaches the host's loopback services.
   - Without `public_dir="none"`, quickemu shares your XDG Public folder with the guest, read and write. On a system where that folder is unset, this can be your home folder.
   - A SPICE viewer shares the same folder while its window is open. `vmlab` starts `spicy` with an empty, read-only folder instead. A viewer that you start by hand needs `--spice-shared-dir` with an empty folder.
4. Inside the guest:
   - Create the `mac-user` account (default `lab`) with passwordless `sudo` and add `~/.ssh/vmlab_ed25519.pub` to `~/.ssh/authorized_keys`.
   - Enable Remote Login (`launchctl enable system/com.openssh.sshd`).
   - Enable automatic console login and disable display sleep, system sleep and the screensaver so screenshots and GUI tests run over SSH without a black screen.
   - Create `~/lab/venv` with `pytest` if you use `vmlab mac test`. Install packages with `pip install --only-binary=:all:` to avoid triggering the Xcode Command Line Tools GUI prompt.
   - Detach the recovery image from the `.conf` file after installation so OpenCore boots the installed disk directly.
