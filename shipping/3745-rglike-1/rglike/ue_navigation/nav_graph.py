"""Declarations and source for the RGL ground navigation observation."""
from pathlib import Path


def fields_source():
    return '''
    "RglNavResult3745": L.get_basic_type_by_name("string"),
    "RglNavAttempts3745": L.get_basic_type_by_name("int"),
    "RglNavNextSample3745": L.get_basic_type_by_name("real"),
    "RglNavProjection3745": L.get_struct_type(u.Vector.static_struct()),
'''


def declarations_source():
    return '''
for rgl_nav_function in ("ResetRglNav3745", "SampleRglNav3745"):
    L.add_function_graph(bp, rgl_nav_function)
'''


def body_source():
    return Path(__file__).with_name("nav_body.py").read_text(encoding="utf-8")
