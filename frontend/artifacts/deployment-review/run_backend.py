"""Run validation with the isolated runtime and the project's Python packages."""
import os
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
PACKAGES = ROOT.parents[2] / "backend" / ".venv" / "Lib" / "site-packages"
sys.path[:0] = [str(BACKEND), str(BACKEND / "tests"), str(ROOT / "locked-packages"), str(PACKAGES)]
os.chdir(BACKEND)
sys.dont_write_bytecode = True
module = sys.argv.pop(1) if len(sys.argv) > 1 else "pytest"
runpy.run_module(module, run_name="__main__", alter_sys=True)
