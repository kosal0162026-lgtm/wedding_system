"""Keep audit tooling separate from the packages used by application tests."""
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True
runpy.run_module("pip_audit", run_name="__main__", alter_sys=True)
