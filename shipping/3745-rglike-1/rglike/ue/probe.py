"""Compile branch-only functions together without re-authoring the ordinary game."""
from pathlib import Path
import runpy
import gc
import sys
sys.dont_write_bytecode=True
env=runpy.run_path(str(Path(__file__).with_name('author.py')),init_globals={'rgl_preview_only':True})
env.clear()
gc.collect()
