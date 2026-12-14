# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded fixture-only GPU consistency checks; no device IO or performance claims.

Future native integration owns CDP, observer/nativeTouch/checkscope, and capture.
Navigate to fixtures/gpu-frame-integrity.html once, retain its first valid result,
then bracket each *fresh full-panel* FB capture with frameIntegrityResult(). Pass
those states to check_capture, carrying the prior returned sample. Request
frameIntegrityWitness() exactly once and wait for witnesses == 1 in a later RAF;
validate_page(..., require_witness=True) before frameIntegrityFinish(). The page
fails after 90 seconds and on loss, resize, or serial exhaustion; no JIT/policy
changes or context rebuilds are allowed. Sampling cadence is caller-owned, not
an FPS threshold. Observer/process identity and trusted input are separate gates.

geometry is native_profile_geometry.ProfileGeometry (business panel width/height,
rotation, toolbar), not its raw DRM envelope/crop. viewport is the exact CSS/draw
buffer (width, height-toolbar), DPR 1. Decode uses the actual scanout_point with
toolbar offset. RGB images are implicitly opaque; RGBA requires alpha == 255.
Only known marker pixels (tolerance 4) and the 25 scene probes (tolerance 8) are
checked. This proves consistency of sampled captured FBs, not physical scanline
atomicity, every pixel/every frame, long-term endurance, or arbitrary web pages.
"""

MAGIC = 0xA65C
MARKER_WIDTH, MARKER_HEIGHT = 24, 16


def _integer(value, low, high, label):
    assert type(value) is int and low <= value <= high, 'Invalid ' + label
    return value


def _nonce(value):
    assert isinstance(value, (list, tuple)) and len(value) == 2, 'Invalid nonce'
    return tuple(_integer(v, 0, 65535, 'nonce') for v in value)


def marker_origins(width, height):
    return ((4, 4), (width - 28, 4), (4, height - 20), (width - 28, height - 20),
            ((width - 24) // 2, (height - 16) // 2))


def scene_points(width, height):
    """One probe per 5x5 grid position, moving marker-covered probes sideways."""
    result = []
    for row in range(5):
        for col in range(5):
            x, y = (2 * col + 1) * width // 10, (2 * row + 1) * height // 10
            for ox, oy in marker_origins(width, height):
                if ox <= x < ox + 24 and oy <= y < oy + 16:
                    x = ox + 26 if ox + 26 < width else ox - 2
            assert all(not (ox <= x < ox + 24 and oy <= y < oy + 16)
                       for ox, oy in marker_origins(width, height)), 'Scene probe inside marker'
            result.append((x, y))
    return result


def scene_rgb(x, y, frame, nonce):
    hi, lo = nonce
    q = ((x + (frame + lo) % 32) // 16 + (y + (frame + hi) % 32) // 16) % 2
    return (32 + (x * 3 + y * 5 + frame * 37 + hi + q * 61) % 192,
            32 + (x * 7 + y * 3 + frame * 53 + lo + q * 29) % 192,
            32 + (x + y * 11 + frame * 71 + hi + lo + q * 47) % 192)


def decode(image, geometry, expected_nonce, viewport):
    """Decode a PIL-compatible exact rotated full-panel RGB(A) capture or fail.

    Return the shared frame/nonce plus checked scanout points. All four pixels
    of all 96 marker cells are checked in each of five blocks, not averaged.
    No scaling, clipping, channel swapping, envelope cropping, or white heuristics.
    Freshness requires check_capture; an isolated image cannot establish time.
    """
    # Lazy import avoids the trial's checker-import cycle and any device IO here.
    from miniapp_rotation_trial import scanout_point

    width = _integer(geometry.width, 96, 4096, 'panel width')
    height = _integer(geometry.height, 80, 4096, 'panel height')
    toolbar = _integer(geometry.toolbar, 0, height - 80, 'toolbar')
    rotation = _integer(geometry.rotation, 0, 270, 'rotation')
    assert rotation in (0, 90, 180, 270), 'Invalid rotation'
    assert isinstance(viewport, (list, tuple)) and len(viewport) == 2, 'Invalid viewport'
    w = _integer(viewport[0], 96, 4096, 'viewport width')
    h = _integer(viewport[1], 80, 4096, 'viewport height')
    assert (w, h) == (width, height - toolbar) and w * h <= 4194304, 'Viewport scaling/clipping'
    size = (height, width) if rotation in (90, 270) else (width, height)
    assert image.size == size, 'Capture must be exact rotated full panel, not DRM envelope'
    assert image.mode in ('RGB', 'RGBA'), 'Capture must be RGB or RGBA'
    nonce = _nonce(expected_nonce)
    points, markers = [], []

    def pixel(x, y, kind):
        point = scanout_point(x, toolbar + y, width, height, rotation)
        value = image.getpixel(point)
        assert len(value) in (3, 4) and (len(value) == 3 or value[3] == 255), 'Nonopaque ' + kind
        points.append(dict(kind=kind, viewport=(x, y), scanout=point, rgb=value[:3]))
        return value[:3]

    for ox, oy in marker_origins(w, h):
        words = [0] * 6
        for bit in range(96):
            x, y = ox + (bit % 12) * 2, oy + (bit // 12) * 2
            values = [pixel(x + dx, y + dy, 'marker') for dy in range(2) for dx in range(2)]
            decoded = []
            for rgb in values:
                if max(abs(v) for v in rgb) <= 4:
                    decoded.append(0)
                elif max(abs(v - 255) for v in rgb) <= 4:
                    decoded.append(1)
                else:
                    raise AssertionError('Marker color/scaling mismatch')
            assert len(set(decoded)) == 1, 'Mixed marker cell'
            words[bit // 16] |= decoded[0] << (bit % 16)
        hi, lo, frame, checksum, magic, inverse = words
        assert (hi, lo) == nonce, 'Nonce mismatch (stale/replaced page)'
        assert magic == MAGIC and inverse == 65535 - frame, 'Marker sentinel/inverse mismatch'
        assert checksum == (hi * 3 + lo * 5 + frame * 7 + MAGIC) % 65536, 'Marker checksum mismatch'
        assert 1 <= frame <= 65535, 'Invalid frame serial'
        markers.append(frame)
    assert len(set(markers)) == 1, 'Mixed frame serials within captured FB'
    frame = markers[0]
    for x, y in scene_points(w, h):
        rgb = pixel(x, y, 'scene')
        assert max(abs(a - b) for a, b in zip(rgb, scene_rgb(x, y, frame, nonce))) <= 8, \
            'Scene pixel mismatch (white/mixed/stale/color corruption)'
    return dict(frame=frame, nonce=nonce, points=points)


def validate_page(value, initial, viewport, minimum_frames=1, require_witness=False):
    """Validate actual fixture state. Renderer info must explicitly identify Mali."""
    assert isinstance(value, dict) and isinstance(initial, dict), 'Missing fixture state'
    required = {'token', 'url', 'nonceHi', 'nonceLo', 'builds', 'lost', 'restored',
                'frames', 'frameID', 'width', 'height', 'dpr', 'renderer',
                'contextVersion', 'error', 'finished', 'witnesses', 'witness'}
    assert required <= value.keys() and required <= initial.keys(), 'Incomplete fixture state'
    assert isinstance(value.get('token'), str) and value['token'], 'Missing page token'
    assert isinstance(value.get('url'), str) and value['url'], 'Missing page URL'
    for key in ('token', 'url', 'nonceHi', 'nonceLo', 'renderer', 'contextVersion'):
        assert value[key] == initial[key], 'Page/context identity changed: ' + key
    assert value['error'] == '', str(value['error'])
    for key, expected in (('builds', 1), ('lost', 0), ('restored', 0), ('dpr', 1)):
        assert type(value[key]) is int and value[key] == expected, 'Invalid retained context: ' + key
    assert type(value['contextVersion']) is int and value['contextVersion'] in (1, 2)
    assert isinstance(value['renderer'], str) and 'Mali' in value['renderer'], 'No Mali renderer info'
    assert type(value['finished']) is bool
    assert isinstance(viewport, (tuple, list)) and len(viewport) == 2, 'Invalid viewport'
    assert (value['width'], value['height']) == tuple(viewport), 'Viewport changed'
    _integer(value['width'], 96, 4096, 'width')
    _integer(value['height'], 80, 4096, 'height')
    assert value['width'] * value['height'] <= 4194304, 'Unsupported viewport'
    frames = _integer(value['frames'], 1, 65535, 'frames')
    assert type(value['frameID']) is int and value['frameID'] == frames, 'Incoherent frame state'
    _integer(minimum_frames, 1, 65535, 'minimum frames')
    assert frames >= max(minimum_frames, _integer(initial['frames'], 1, 65535, 'initial frames')), \
        'Stale/stopped fixture frames'
    nonce = _nonce((value['nonceHi'], value['nonceLo']))
    count = _integer(value['witnesses'], 0, 1, 'witness count')
    if count:
        witness = value['witness']
        assert isinstance(witness, dict) and {'frame', 'nonce', 'checkedPixels'} <= witness.keys(), \
            'Missing readback witness'
        _integer(witness['frame'], 1, frames, 'readback frame')
        assert _nonce(witness['nonce']) == nonce, 'Readback nonce mismatch'
        assert type(witness['checkedPixels']) is int and witness['checkedPixels'] == 1945, \
            'Incomplete readback witness'
    else:
        assert value['witness'] is None, 'Unexpected readback witness'
    assert not require_witness or count == 1, 'No explicit RAF readback witness'
    assert not value['finished'] or count == 1, 'Finished without readback witness'
    if initial['witnesses'] == 1:
        assert count == 1 and value['witness'] == initial['witness'], 'Readback witness changed/replayed'
    assert not initial['finished'] or value['finished'], 'Finished page restarted'
    return value


def check_capture(image, geometry, before, after, previous=None):
    """Check a capture bracket and serial progress, without manufacturing GPU proof.

    Caller must keep the original initial state and call validate_page against it
    too. previous is the prior result from this function, never a synthetic frame.
    Exact brackets deliberately reject presentation-lag/stale captures; callers
    must arrange capture ordering, not relax the serial range or silently retry.
    """
    viewport = (geometry.width, geometry.height - geometry.toolbar)
    validate_page(before, before, viewport)
    validate_page(after, before, viewport, minimum_frames=before['frames'])
    if previous is not None:
        assert isinstance(previous, dict) and {'token', 'nonce', 'frame'} <= previous.keys(), \
            'Incomplete previous capture'
        _integer(previous['frame'], 1, 65535, 'previous frame')
        assert previous['token'] == before['token'] and _nonce(previous['nonce']) == \
            (before['nonceHi'], before['nonceLo']), 'Previous capture identity mismatch'
    result = decode(image, geometry, (before['nonceHi'], before['nonceLo']), viewport)
    assert before['frames'] <= result['frame'] <= after['frames'], 'Stale/out-of-bracket captured frame'
    if previous is not None:
        assert result['frame'] > previous['frame'], 'Stale/replayed captured frame'
    result['token'] = before['token']
    return result
