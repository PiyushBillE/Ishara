"""Samvaad: Streamlit Cloud starts here. The app itself is src/app.py (all code lives in src/)."""
import runpy
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
runpy.run_path(str(SRC / "app.py"), run_name="__main__")
