"""Decode private native scene evidence; this never writes input permission."""
import struct

WIRE = struct.Struct('<IIQ32s5I20i4x')


def decode_host_scene(payload, session):
    assert len(payload) == WIRE.size == 152, 'Unexpected host scene ABI'
    magic, version, observed, owner, state, width, height, count, opacity, *coordinates = WIRE.unpack(payload)
    assert magic == 0x50485331 and version == 1 and observed > 0
    assert owner.decode('ascii') == session and len(session) == 32
    assert state in (0, 1, 2) and 64 <= width <= 4096 and 64 <= height <= 4096
    assert 0 <= opacity <= 1 and opacity <= count <= 5
    assert state == 1 or not count
    rectangles = []
    for index in range(count):
        x, y, w, h = coordinates[index*4:index*4+4]
        assert 0 <= x < width and 0 <= y < height and 0 < w <= width-x and 0 < h <= height-y
        rectangles.append(dict(x=x, y=y, width=w, height=h))
    return dict(observed_us=observed, session=session, state=state, width=width, height=height,
                opacity_count=opacity, reserved=rectangles)
