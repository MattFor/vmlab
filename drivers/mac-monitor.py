"""Send HMP commands to a QEMU monitor Unix socket ($MONITOR): mac-monitor.py "cmd1" "cmd2" ..."""

from __future__ import annotations

import os
import socket
import sys
import time
from collections.abc import Callable, Sequence


def drain(sock: socket.socket) -> str:
	out = b""
	try:
		while True:
			chunk = sock.recv(65536)
			if not chunk:
				break
			out += chunk
			if out.endswith(b"(qemu) "):
				break
	except TimeoutError:
		pass
	return out.decode(errors="replace")


def clean_reply(reply: str) -> list[str]:
	# HMP echoes each typed character with escape codes; keep only the real output lines
	cleaned = reply.replace("\r", "")
	return [line for line in cleaned.split("\n") if line and "\x1b[" not in line and not line.startswith("(qemu)")]


def run_commands(
	sock: socket.socket,
	commands: Sequence[str],
	*,
	sleep: Callable[[float], None] = time.sleep,
) -> list[str]:
	drain(sock)
	outputs: list[str] = []
	for cmd in commands:
		if cmd.startswith("sleep "):
			sleep(float(cmd.split()[1]))
			continue
		sock.sendall(cmd.encode() + b"\n")
		lines = clean_reply(drain(sock))
		if lines:
			outputs.append("\n".join(lines))
	return outputs


def main(argv: Sequence[str] | None = None) -> None:
	monitor_path = os.environ.get("MONITOR") or os.environ.get("VMLAB_MONITOR")
	if not monitor_path:
		raise SystemExit("mac-monitor: monitor socket path is required (set MONITOR)")
	commands = sys.argv[1:] if argv is None else argv
	with socket.socket(socket.AF_UNIX) as sock:
		sock.connect(monitor_path)
		sock.settimeout(2)
		for block in run_commands(sock, commands):
			print(block)


if __name__ == "__main__":
	main()
