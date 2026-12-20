"""Shared QMP input event builders and step parser for vmlab drivers."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

ALIASES: dict[str, str] = {
	"win": "meta_l",
	"cmd": "meta_l",
	"opt": "alt",
	"option": "alt",
	"enter": "ret",
	"esc": "esc",
	"space": "spc",
}

SHIFTED: dict[str, str] = {
	"!": "1",
	"@": "2",
	"#": "3",
	"$": "4",
	"%": "5",
	"^": "6",
	"&": "7",
	"*": "8",
	"(": "9",
	")": "0",
	"_": "minus",
	"+": "equal",
	"{": "bracket_left",
	"}": "bracket_right",
	"|": "backslash",
	":": "semicolon",
	'"': "apostrophe",
	"<": "comma",
	">": "dot",
	"?": "slash",
	"~": "grave_accent",
}

PLAIN: dict[str, str] = {
	" ": "spc",
	"-": "minus",
	"=": "equal",
	"[": "bracket_left",
	"]": "bracket_right",
	"\\": "backslash",
	";": "semicolon",
	"'": "apostrophe",
	",": "comma",
	".": "dot",
	"/": "slash",
	"`": "grave_accent",
	"\n": "ret",
	"\t": "tab",
}


def parse_screen(spec: str | None, default: tuple[int, int]) -> tuple[int, int]:
	if not spec:
		return default
	parts = spec.lower().split("x")
	if len(parts) != 2:
		raise ValueError(f"invalid screen size {spec!r}; expected WxH")
	w, h = int(parts[0]), int(parts[1])
	if w <= 1 or h <= 1:
		raise ValueError(f"screen dimensions must exceed 1: {spec!r}")
	return w, h


def qmp_command(cmd: str, **args: Any) -> dict[str, Any]:
	return {"execute": cmd, "arguments": args} if args else {"execute": cmd}


def scale_axis(pos: float, size: int) -> int:
	return int(pos * 32767 / (size - 1))


def abs_move_events(x: float, y: float, width: int, height: int) -> list[dict[str, Any]]:
	return [
		{"type": "abs", "data": {"axis": "x", "value": scale_axis(x, width)}},
		{"type": "abs", "data": {"axis": "y", "value": scale_axis(y, height)}},
	]


def button_event(name: str, down: bool) -> dict[str, Any]:
	return {"type": "btn", "data": {"down": down, "button": name}}


def resolve_key(code: str) -> str:
	return ALIASES.get(code, code)


def key_event(code: str, down: bool) -> dict[str, Any]:
	return {"type": "key", "data": {"down": down, "key": {"type": "qcode", "data": code}}}


def chord_codes(spec: str) -> list[str]:
	if not spec:
		raise ValueError("empty key chord")
	return [resolve_key(c) for c in spec.split("-")]


def chord_events(spec: str) -> list[dict[str, Any]]:
	codes = chord_codes(spec)
	return [*(key_event(c, True) for c in codes), *(key_event(c, False) for c in reversed(codes))]


def char_to_chord(ch: str) -> str:
	if ch.isascii() and ch.isalpha() and ch.isupper():
		return "shift-" + ch.lower()
	if ch.isascii() and ch.isalnum():
		return ch
	if ch in PLAIN:
		return PLAIN[ch]
	if ch in SHIFTED:
		return "shift-" + SHIFTED[ch]
	raise ValueError(f"cannot type {ch!r}")


def parse_steps(argv: Sequence[str]) -> list[tuple[Any, ...]]:
	args = list(argv)
	steps: list[tuple[Any, ...]] = []
	while args:
		op = args.pop(0)
		if op in ("click", "dclick", "rclick", "move"):
			if len(args) < 2:
				raise ValueError(f"{op} requires X Y")
			x, y = float(args.pop(0)), float(args.pop(0))
			if op == "move":
				steps.append(("move", x, y))
			else:
				btn = "right" if op == "rclick" else "left"
				times = 2 if op == "dclick" else 1
				steps.append(("click", x, y, btn, times))
		elif op == "drag":
			if len(args) < 4:
				raise ValueError("drag requires X1 Y1 X2 Y2")
			x1, y1, x2, y2 = (float(args.pop(0)) for _ in range(4))
			steps.append(("drag", x1, y1, x2, y2))
		elif op == "key":
			if not args:
				raise ValueError("key requires a key spec")
			steps.append(("key", args.pop(0)))
		elif op in ("down", "up"):
			if not args:
				raise ValueError(f"{op} requires a key name")
			steps.append((op, resolve_key(args.pop(0))))
		elif op == "wheel":
			if not args:
				raise ValueError("wheel requires an integer count")
			steps.append(("wheel", int(args.pop(0))))
		elif op == "type":
			if not args:
				raise ValueError("type requires text")
			steps.append(("type", args.pop(0)))
		elif op == "wait":
			if not args:
				raise ValueError("wait requires seconds")
			steps.append(("wait", float(args.pop(0))))
		else:
			raise ValueError(f"unknown step {op}")
	return steps
