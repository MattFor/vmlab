"""Drive a QEMU VM over its Unix QMP socket ($QMP).

Steps, run in order:
  click X Y | dclick X Y | rclick X Y | move X Y | drag X1 Y1 X2 Y2
  key ctrl-f2 | down KEY | up KEY | wheel N | type TEXT | wait SECONDS

X/Y are guest screen pixels (default 1920x1080, override with VMLAB_SCREEN=WxH).
"""

from __future__ import annotations

import json
import os
import socket
import sys
import time
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from qmp_events import (
	abs_move_events,
	button_event,
	char_to_chord,
	chord_codes,
	key_event,
	parse_screen,
	parse_steps,
	qmp_command,
)

DEFAULT_SCREEN = (1920, 1080)


class _ByteStream(Protocol):
	def readline(self) -> bytes: ...
	def write(self, data: bytes, /) -> int: ...
	def flush(self) -> None: ...


class QmpClient:
	def __init__(self, stream: _ByteStream) -> None:
		self.stream = stream

	def handshake(self) -> dict[str, Any]:
		self.stream.readline()  # QMP greeting
		return self.call("qmp_capabilities")

	def call(self, cmd: str, **args: Any) -> dict[str, Any]:
		payload = json.dumps(qmp_command(cmd, **args)).encode() + b"\n"
		self.stream.write(payload)
		self.stream.flush()
		while True:
			raw = self.stream.readline()
			if not raw:
				raise EOFError("QMP socket closed before reply")
			reply: dict[str, Any] = json.loads(raw)
			if "return" in reply or "error" in reply:
				if "error" in reply:
					print("error:", reply["error"], file=sys.stderr)
				return reply

	def send(self, *events: dict[str, Any]) -> dict[str, Any]:
		return self.call("input-send-event", events=list(events))


def run_steps(
	client: QmpClient,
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
		for i in range(1, count + 1):  # toolkits start a drag only after the pointer moves a few pixels
			move(x1 + (x2 - x1) * i / count, y1 + (y2 - y1) * i / count)
			sleep(0.04)
		sleep(0.3)
		button("left", False)

	def chord(spec: str) -> None:
		codes = chord_codes(spec)
		for c in codes:
			client.send(key_event(c, True))
			sleep(0.03)
		sleep(0.05)
		for c in reversed(codes):
			client.send(key_event(c, False))
			sleep(0.03)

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
				sleep(0.02)
		elif op == "wait":
			sleep(step[1])
		else:
			raise ValueError(f"unknown step {op}")
		sleep(0.25)


def main(argv: Sequence[str] | None = None) -> None:
	qmp_path = os.environ.get("QMP") or os.environ.get("VMLAB_QMP")
	if not qmp_path:
		raise SystemExit("qmp-input: QMP socket path is required (set QMP)")
	try:
		width, height = parse_screen(os.environ.get("VMLAB_SCREEN"), DEFAULT_SCREEN)
		steps = parse_steps(sys.argv[1:] if argv is None else argv)
	except ValueError as exc:
		raise SystemExit(f"qmp-input: {exc}") from None

	with socket.socket(socket.AF_UNIX) as sock:
		sock.connect(qmp_path)
		with sock.makefile("rwb") as stream:
			client = QmpClient(stream)
			client.handshake()
			try:
				run_steps(client, steps, width, height)
			except ValueError as exc:
				raise SystemExit(f"qmp-input: {exc}") from None


if __name__ == "__main__":
	main()
