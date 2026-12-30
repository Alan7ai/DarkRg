"""Declare the manager's synchronous market command and reply."""
from pathlib import Path


def declare_source():
    return """
for _market_field in ('RglMarketCommand3745', 'RglMarketReply3745'):
    assert L.add_member_variable(bp, _market_field, L.get_basic_type_by_name('string')), _market_field
assert L.add_function_graph(bp, 'RglMarketSend3745')
"""


def graph_source():
    return Path(__file__).with_name('market_send_graph.py').read_text(encoding='utf-8')
