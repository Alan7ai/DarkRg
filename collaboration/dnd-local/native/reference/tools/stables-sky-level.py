"""Locate and extend the cooked PersistentLevel actor array for the Stables sky."""
import struct


def locate_actor_array(payload, direct_children, expected_offset, expected_count):
    count = struct.unpack_from('<I', payload, expected_offset)[0]
    if count != expected_count:
        raise ValueError('Unexpected PersistentLevel actor count')
    references = struct.unpack_from(f'<{count}i', payload, expected_offset + 4)
    live_references = [reference for reference in references if reference]
    if set(live_references) != direct_children or len(live_references) != len(direct_children):
        raise ValueError('Actor array does not match the direct exports of PersistentLevel')
    return references


def register_stables_sky(payload, direct_children, sky_export_index):
    offset = 1183
    references = locate_actor_array(payload, direct_children, offset, 869)
    sky_reference = sky_export_index + 1
    if sky_reference <= 0 or sky_reference in references:
        raise ValueError('Sky export is not a new local actor')
    end = offset + 4 + len(references) * 4
    return (payload[:offset] + struct.pack('<I', len(references) + 1)
            + payload[offset + 4:end] + struct.pack('<i', sky_reference) + payload[end:])


def remap_sky_payloads(donor, actor_index, material_import_index):
    """Extract the pinned native actor, root and mesh with destination references."""
    import hashlib
    if hashlib.sha256(donor).hexdigest() != 'ed3208dff9b3aa2130706486b9f09a596b2e14b3f9bb21056eb366fe340ccead':
        raise ValueError('Sky donor package changed')
    if actor_index < 0 or material_import_index < 0:
        raise ValueError('Invalid destination index')
    header = 10738
    layouts = (
        (3412, 93, {6: (47, actor_index + 3), 10: (43, actor_index + 2),
                    14: (43, actor_index + 2), 22: (43, actor_index + 2),
                    26: (47, actor_index + 3)}),
        (5065633, 15, {}),
        (5065678, 94, {60: (-70, -material_import_index - 1), 68: (43, actor_index + 2)}),
    )
    result = []
    for offset, size, references in layouts:
        payload = bytearray(donor[header + offset:header + offset + size])
        for position, (original, replacement) in references.items():
            if struct.unpack_from('<i', payload, position)[0] != original:
                raise ValueError('Unexpected donor object reference')
            struct.pack_into('<i', payload, position, replacement)
        result.append(bytes(payload))
    return tuple(result)
