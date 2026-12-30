"""Blueprint sources for requesting and confirming one local equipment reward."""

from pathlib import Path


def declare_source():
    return Path(__file__).with_name('members.py').read_text(encoding='utf-8')


def graph_source():
    return Path(__file__).with_name('graphs.py').read_text(encoding='utf-8')
