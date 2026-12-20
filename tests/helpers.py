"""Shared test helpers for vmlab (runs under both pytest and stdlib unittest)."""

from __future__ import annotations

import importlib.util
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parent.parent
DRIVERS_DIR = REPO_ROOT / "drivers"
VMLAB_BIN = REPO_ROOT / "vmlab"

if str(DRIVERS_DIR) not in sys.path:
	sys.path.insert(0, str(DRIVERS_DIR))


def load_script_module(name: str, path: Path) -> ModuleType:
	spec = importlib.util.spec_from_file_location(name, path)
	assert spec is not None and spec.loader is not None
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


def write_executable(path: Path, body: str) -> Path:
	path.write_text(body, encoding="utf-8")
	path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
	return path


class VmlabEnv:
	def __init__(self) -> None:
		self._tmp = tempfile.TemporaryDirectory()
		self.root = Path(self._tmp.name)
		self.fake_bin = self.root / "fake-bin"
		self.fake_bin.mkdir()
		self.config_dir = self.root / "config" / "vmlab"
		self.config_dir.mkdir(parents=True)
		self.config_file = self.config_dir / "config"
		self.state_dir = self.root / "cache" / "vmlab"
		self.data_dir = self.root / "data" / "vmlab"
		self.home_dir = self.root / "home"
		self.home_dir.mkdir()
		self.log_file = self.root / "calls.log"
		self.install_default_stubs()

	def cleanup(self) -> None:
		self._tmp.cleanup()

	def base_env(self, extra: dict[str, str] | None = None) -> dict[str, str]:
		env = {
			"PATH": f"{self.fake_bin}:{os.environ.get('PATH', '/usr/bin:/bin')}",
			"HOME": str(self.home_dir),
			"XDG_CONFIG_HOME": str(self.root / "config"),
			"XDG_CACHE_HOME": str(self.root / "cache"),
			"XDG_DATA_HOME": str(self.root / "data"),
			"VMLAB_CONFIG": str(self.config_file),
			"VMLAB_STATE_DIR": str(self.state_dir),
			"VMLAB_CALL_LOG": str(self.log_file),
		}
		if extra:
			env.update(extra)
		return env

	def add_stub(self, name: str, script: str) -> Path:
		return write_executable(self.fake_bin / name, script)

	def install_default_stubs(self) -> None:
		# Default fake virsh / pgrep / ss so tests never inspect real host VMs.
		self.add_stub(
			"virsh",
			"""#!/usr/bin/env bash
printf 'virsh %s\\n' "$*" >> "$VMLAB_CALL_LOG"
case "${3:-}" in
    list) exit 0 ;;
    domstate) echo "shut off"; exit 0 ;;
    domifaddr) exit 0 ;;
    domdisplay) exit 0 ;;
    shutdown|start) echo "ok"; exit 0 ;;
    *) exit 0 ;;
esac
""",
		)
		self.add_stub("pgrep", "#!/usr/bin/env bash\nexit 1\n")
		self.add_stub("ss", "#!/usr/bin/env bash\nexit 0\n")
		self.add_stub("setsid", "#!/usr/bin/env bash\nprintf 'setsid %s\\n' \"$*\" >> \"$VMLAB_CALL_LOG\"\nexit 0\n")

	def run(self, *args: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
		return subprocess.run(
			[str(VMLAB_BIN), *args],
			env=self.base_env(extra_env),
			capture_output=True,
			text=True,
			check=False,
		)

	def eval_bash(self, snippet: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
		cmd = f'source "{VMLAB_BIN}"; init_config; {snippet}'
		return subprocess.run(
			["bash", "-c", cmd],
			env=self.base_env(extra_env),
			capture_output=True,
			text=True,
			check=False,
		)
