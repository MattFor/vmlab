"""Set the GNOME (mutter) monitor scale for this session: python3 gnome-scale.py 2"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> None:
	args = sys.argv[1:] if argv is None else argv
	if len(args) != 1:
		raise SystemExit("usage: gnome-scale.py SCALE")
	scale = float(args[0])

	from gi.repository import Gio, GLib  # pyright: ignore[reportMissingImports]

	bus = Gio.bus_get_sync(Gio.BusType.SESSION)
	proxy = Gio.DBusProxy.new_sync(
		bus,
		0,
		None,
		"org.gnome.Mutter.DisplayConfig",
		"/org/gnome/Mutter/DisplayConfig",
		"org.gnome.Mutter.DisplayConfig",
	)
	serial, monitors, _, _ = proxy.call_sync("GetCurrentState", None, 0, -1, None).unpack()
	conn = monitors[0][0][0]
	mode = next(m[0] for m in monitors[0][1] if m[6].get("is-current"))
	cfg = [(0, 0, scale, 0, True, [(conn, mode, {})])]
	proxy.call_sync(
		"ApplyMonitorsConfig", GLib.Variant("(uua(iiduba(ssa{sv}))a{sv})", (serial, 1, cfg, {})), 0, -1, None
	)


if __name__ == "__main__":
	main()
