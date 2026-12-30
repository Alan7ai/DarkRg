"""Inlined in the alternate manager's field declarations."""

for _map_name, _map_type in {
    'Owner': L.get_object_reference_type(u.PlayerController),
    'Input': dev_input_type,
    'Texture': L.get_object_reference_type(u.Object),
    'Nonce': L.get_basic_type_by_name('string'),
    'Room': L.get_basic_type_by_name('string'),
    'Path': L.get_basic_type_by_name('string'),
    'Displayed': L.get_basic_type_by_name('bool'),
    'NextMask': L.get_basic_type_by_name('real'),
    'NextBind': L.get_basic_type_by_name('real'),
    'MiniFound': L.get_basic_type_by_name('bool'),
    'FullFound': L.get_basic_type_by_name('bool'),
}.items():
    assert L.add_member_variable(bp, 'RglMap' + _map_name + '3745', _map_type), _map_name

for _map_proc in ('Pulse', 'Suspend', 'Release', 'Lookup', 'Pose', 'SuppressMini'):
    L.add_function_graph(bp, 'RglMap' + _map_proc + '3745')
