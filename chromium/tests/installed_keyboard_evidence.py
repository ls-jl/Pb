# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Pure native-keyboard evidence checks; synthetic unit images are NOT DRM proof.

The installed actor supplies owner-checked retained scanout receipts and images.
Geometry predicts regions only: pixels and held-contact evidence must agree.
No OCR, JS, IME edits, device calls, or fixture-to-device acceptance shortcuts.
"""
import math

from PIL import Image


def require(value, message):
    if not value:
        raise AssertionError(message)


def logical_image(image, geometry):
    size = tuple(geometry['logical_size'])
    a, b, c, d, e, f = geometry['affine']
    require((a*a+b*b, c*c+d*d, a*c+b*d) == (1, 1, 0), 'Non-orthogonal keyboard transform')
    require(tuple(image.size) == tuple(geometry['physical_size']), 'Wrong physical capture size')
    # PIL already maps output pixel centres; use the Views edge transform as-is.
    return image.convert('RGB').transform(size, Image.Transform.AFFINE,
        (a, c, e, b, d, f), Image.Resampling.NEAREST)


def crop(image, bounds, inset=0):
    x, y, w, h = map(int, bounds)
    require(w > 2*inset and h > 2*inset and x >= 0 and y >= 0 and
            x+w <= image.width and y+h <= image.height, 'Clipped evidence region')
    return image.crop((x+inset, y+inset, x+w-inset, y+h-inset))


def green(color):
    r, g, b = color[:3]
    return g > r+35 and g > b+35


def blue(color):
    r, g, b = color[:3]
    return b > g+25 and b > r+40


def components(points, minimum=1):
    points = set(points)
    result = []
    while points:
        queue = [points.pop()]
        group = []
        while queue:
            x, y = queue.pop()
            group.append((x, y))
            for neighbour in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
                if neighbour in points:
                    points.remove(neighbour)
                    queue.append(neighbour)
        if len(group) >= minimum:
            xs, ys = zip(*group)
            result.append((min(xs), min(ys), max(xs)+1, max(ys)+1))
    return result


def carets(image):
    return [box for box in components(((x, y) for y in range(image.height)
        for x in range(image.width) if green(image.getpixel((x, y)))), 8)
        if box[2]-box[0] <= 6 and box[3]-box[1] >= 10]


def body_signature(image):
    # Cursor blink is not a text change. A selection highlight is not text ink.
    from collections import Counter
    background = Counter(image.getdata()).most_common(1)[0][0]
    return tuple(not green(pixel) and not blue(pixel) and
        max(abs(pixel[i]-background[i]) for i in range(3)) > 45
        for pixel in image.getdata())


def line_bands(image):
    mask = body_signature(image)
    rows = [y for y in range(image.height)
            if sum(mask[y*image.width:(y+1)*image.width]) >= 4]
    bands = []
    for y in rows:
        if not bands or y > bands[-1][1]+1:
            bands.append([y, y])
        else:
            bands[-1][1] = y
    return [band for band in bands if band[1]-band[0] >= 4]


def capture_receipt(receipt, previous=None, *, held=False):
    require(receipt.get('source') == 'retained_drm_scanout' and
            receipt.get('released') is True, 'No released retained DRM lease')
    for key in ('plane', 'fb', 'serial', 'width', 'height', 'pitch'):
        require(type(receipt.get(key)) is int and receipt[key] > 0, 'Invalid DRM receipt')
    if previous:
        require(all(receipt[key] == previous[key] for key in ('plane', 'width', 'height')),
                'Capture source/plane changed')
        require(receipt['serial'] >= previous['serial'], 'Retained frame serial regressed')
    if held:
        require(type(receipt.get('contact_before')) is int and
                type(receipt.get('contact_after')) is int and
                receipt['contact_before'] == receipt['contact_after'] == 1,
                'Magnifier image was not acquired while the one owned finger was held')
    return dict(source=receipt['source'], plane=receipt['plane'], serial=receipt['serial'],
                lease_released=True, held_during_lease=held)


def popup_evidence(geometry, before, after):
    anchor = next(key['rect'] for key in geometry['keys'] if key['action'] == 'language')
    x, y, w, h = geometry['popup']
    ax, ay, aw, ah = anchor
    lw, lh = geometry['logical_size']
    require(w > 0 and h > 0 and 0 <= x and 0 <= y and x+w <= lw and y+h <= ay,
            'Language popup is not above the actual language button')
    require(ay-(y+h) <= 8, 'Language popup is detached from its anchor')
    ideal = max(4, min(ax+(aw-w)/2, lw-w-4))
    require(abs(x-ideal) <= 2, 'Language popup is not horizontally anchored/clamped')
    first = crop(logical_image(before, geometry), (x, y, w, h))
    second = crop(logical_image(after, geometry), (x, y, w, h))
    changed = sum(max(abs(a[i]-b[i]) for i in range(3)) > 24
                  for a, b in zip(first.getdata(), second.getdata()))
    require(changed >= max(40, w*h//100), 'No rendered popup at the exported anchored region')
    return dict(panel=[x, y, w, h], anchor=list(anchor), changed_pixels=changed,
                status='pixels_and_exported_anchor_agree')


def magnifier_evidence(geometry, image, finger, receipt):
    capture_receipt(receipt, held=True)
    image = logical_image(image, geometry)
    px, py = finger
    width, height = min(120, image.width-4), min(52, image.height-4)
    x = max(2, min(int(px-width/2), image.width-width-2))
    # The requested move is an EXTRA 52 px above the old h+20 offset.
    unclamped = int(py-height-20-52)
    y = max(2, min(unclamped, image.height-height-2))
    bubble = (x, y, width, height)
    require(py-(y+height) >= 72 or y == 2,
            'Magnifier is not the extra 52 px above the finger')
    centre = crop(image, (x+width//2-6, y+6, 12, height-12))
    require(carets(centre), 'No current green caret pixels in the magnifier centre')
    source = crop(image, geometry['preview'], 8)
    sx, sy = geometry['preview'][:2]
    source_carets = [(left+sx+8, top+sy+8, right+sx+8, bottom+sy+8)
                     for left, top, right, bottom in carets(source)]
    require(any(abs(left-px) <= 35 and top-24 <= py <= bottom+24
                and (bottom <= y or top >= y+height or right <= x or left >= x+width)
                for left, top, right, bottom in source_carets),
            'Same held frame has no source preview caret near the finger outside the bubble')
    return dict(bubble=list(bubble), finger=list(finger), requested_extra_upward_px=52,
        full_offset_observed=unclamped == y,
        clamped=unclamped != y, source_caret=True, magnified_caret=True,
        scope='same retained scanout; no fixture or separate stale caret frame')


def scroll_evidence(geometry, before, scrolled, returned):
    images = [crop(logical_image(image, geometry), geometry['preview'], 8)
              for image in (before, scrolled, returned)]
    bands = [line_bands(image) for image in images]
    require(all(len(rows) >= 3 for rows in bands), 'Native preview did not show multiple text lines')
    masks = [body_signature(image) for image in images]
    changed = sum(a != b for a, b in zip(masks[0], masks[1]))
    restored = sum(a != b for a, b in zip(masks[0], masks[2]))
    require(changed > 30, 'Body did not scroll: unchanged native text pixels')
    require(restored <= max(8, len(masks[0])//1000), 'Reverse scroll did not restore the same text viewport')
    for image in images:
        require(sum(blue(p) for p in image.getdata()) < 12, 'Scroll created or moved a text selection')
    first, last = carets(images[0]), carets(images[2])
    require(len(first) == len(last) == 1, 'No unambiguous before/returned caret')
    require(max(abs(a-b) for a, b in zip(first[0], last[0])) <= 2,
            'Scroll changed the native caret/selection endpoint')
    return dict(visible_lines=[len(rows) for rows in bands], changed_pixels=changed,
                restored_mismatch=restored, caret_restored=True,
                limits='Pixel roundtrip checks collapsed-selection stability; not a hidden text/selection read')


def growth_rounds(geometry, seed_length):
    _, _, width, height = geometry['preview']
    target = (math.ceil(height/18)+5)*math.ceil(width/6)
    rounds = max(1, math.ceil(math.log2(max(1, target/seed_length))))
    require(rounds <= 9 and seed_length*2**rounds <= 8192, 'Multiline trial exceeds its physical-input budget')
    return rounds
