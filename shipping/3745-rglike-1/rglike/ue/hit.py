"""Commandlet entry point for the Roguelike enemy listener only."""
from pathlib import Path
import sys
import unreal as u
sys.dont_write_bytecode = True
Q = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Q))
from fatal import watcher

assert watcher.author(u)
