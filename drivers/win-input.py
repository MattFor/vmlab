"""Drive a libvirt VM over QMP via virsh qemu-monitor-command.

Steps, run in order:
  click X Y | dclick X Y | rclick X Y | move X Y | drag X1 Y1 X2 Y2
  key ctrl-f2 | down KEY | up KEY | wheel N | type TEXT | wait SECONDS

X/Y are guest screen pixels (default 1280x800, override with VMLAB_SCREEN=WxH).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from typing import Any

from qmp_events import (
	abs_move_events,
	button_event,
	char_to_chord,
	chord_events,
	key_event,
	parse_screen,
	parse_steps,
	qmp_command,
)

DEFAULT_SCREEN = (1280, 800)
DEFAULT_DOMAIN = "Windows 11"
DEFAULT_URI = "qemu:///system"


class VirshQmpClient:
	def __init__(
		self,
		domain: str,
		uri: str = DEFAULT_URI,
		*,
		runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
	) -> None:
		self.domain = domain
		self.uri = uri
		self.runner = runner

	def build_argv(self, cmd: str, **args: Any) -> list[str]:
		payload = json.dumps(qmp_command(cmd, **args))
		return ["virsh", "-c", self.uri, "qemu-monitor-command", self.domain, payload]

	def call(self, cmd: str, **args: Any) -> str:
		out = self.runner(self.build_argv(cmd, **args), capture_output=True, text=True)
		if out.returncode or '"error"' in out.stdout:
			print("error:", out.stdout, out.stderr, file=sys.stderr)
		return out.stdout

	def send(self, *events: dict[str, Any]) -> str:
		return self.call("input-send-event", events=list(events))


def run_steps(
	client: VirshQmpClient,
	steps: Sequence[tuple[Any, ...]],
	width: int,
	height: int,
	*,
	sleep: Callable[[float], None] = time.sleep,
) -> None:
	def move(x: float, y: float) -> None:
		client.send(*abs_move_events(x, y, width, height))

	def button(name: str, down: bool) -> None:
		client.send(button_event(name, down))

	def click(x: float, y: float, name: str, times: int) -> None:
		move(x, y)
		sleep(0.15)
		for _ in range(times):
			button(name, True)
			sleep(0.06)
			button(name, False)
			sleep(0.08)

	def drag(x1: float, y1: float, x2: float, y2: float, count: int = 20) -> None:
		move(x1, y1)
		sleep(0.15)
		button("left", True)
		sleep(0.2)
		for i in range(1, count + 1):
			move(x1 + (x2 - x1) * i / count, y1 + (y2 - y1) * i / count)
			sleep(0.04)
		sleep(0.3)
		button("left", False)

	# One virsh round trip per chord: every virsh call costs ~40 ms
	def chord(spec: str) -> None:
		client.send(*chord_events(spec))

	for step in steps:
		op = step[0]
		if op == "move":
			move(step[1], step[2])
		elif op == "click":
			click(step[1], step[2], step[3], step[4])
		elif op == "drag":
			drag(step[1], step[2], step[3], step[4])
		elif op == "key":
			chord(step[1])
		elif op in ("down", "up"):
			client.send(key_event(step[1], op == "down"))
		elif op == "wheel":
			n = step[1]
			btn = "wheel-up" if n > 0 else "wheel-down"
			for _ in range(abs(n)):
				button(btn, True)
				button(btn, False)
				sleep(0.03)
		elif op == "type":
			for ch in step[1]:
				chord(char_to_chord(ch))
		elif op == "wait":
			sleep(step[1])
		else:
			raise ValueError(f"unknown step {op}")
		sleep(0.25)


def main(argv: Sequence[str] | None = None) -> None:
	domain = os.environ.get("DOMAIN", DEFAULT_DOMAIN)
	uri = os.environ.get("VMLAB_LIBVIRT_URI", DEFAULT_URI)
	try:
		width, height = parse_screen(os.environ.get("VMLAB_SCREEN"), DEFAULT_SCREEN)
		steps = parse_steps(sys.argv[1:] if argv is None else argv)
	except ValueError as exc:
		raise SystemExit(f"win-input: {exc}") from None

	client = VirshQmpClient(domain, uri)
	try:
		run_steps(client, steps, width, height)
	except ValueError as exc:
		raise SystemExit(f"win-input: {exc}") from None


if __name__ == "__main__":
	main()
