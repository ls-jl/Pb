# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Read only a static, positively identified MiniApp primary; never call capture UI."""
import json
import re
import shlex
import time


def primary_binding(raw):
    match = re.search(r'^plane\[54\]:[^\n]*\n(.*?)(?=^plane\[|^crtc\[|\Z)', raw, re.M | re.S)
    assert match, 'Missing explicit primary plane 54'
    block = match[1]
    required = ('crtc=video_port0', 'allocated by = miniapp', 'format=AR24 little-endian (0x34325241)',
                'modifier=0x0', 'size=568x1210', 'pitch[0]=2304', 'offset[0]=0',
                'crtc-pos=568x1210+0+0', 'rotation=1')
    assert all(re.search(r'^\s*'+re.escape(value)+r'\s*$', block, re.M) for value in required), 'Not the validated Y07 MiniApp primary'
    fb = re.search(r'^\s+fb=(\d+)\s*$', block, re.M)
    assert fb and int(fb[1]) > 0
    return int(fb[1])


def result_marker(raw):
    rows = raw.splitlines()
    assert rows and re.fullmatch(r'PRIMARY_STATUS:\d+', rows[-1]), 'Missing remote snapshot status'
    status = int(rows[-1].split(':')[1])
    values = [json.loads(line) for line in rows[:-1] if line.startswith('{')]
    assert len(values) == 1, 'Ambiguous snapshot result'
    result = values[0]
    if status == 75:
        assert result.get('primary_snapshot') is False and result.get('status') == 75
        return None
    assert status == 0, 'Read-only snapshot failed: ' + raw
    assert all(type(result.get(key)) is int for key in ('plane','crtc','width','height','fb','stable_samples'))
    assert result.get('primary_snapshot') is True and result.get('plane') == 54 and result.get('crtc') == 68
    assert (result.get('width'), result.get('height')) == (568, 1210)
    assert result.get('stable_samples') == 2 and result.get('read_sync') is True and result.get('not_a_lease') is True
    assert type(result.get('fb')) is int and result['fb'] > 0
    return result


def snapshot(shell, adb, helper, runtime, remote, output, verify_host):
    from PIL import Image
    q = shlex.quote
    history = []
    for attempt in range(10):
        verify_host()
        before = primary_binding(shell('cat /sys/kernel/debug/dri/0/state'))
        path = remote + '/primary-' + str(time.time_ns()) + '.ppm'
        command = 'LD_LIBRARY_PATH=' + q(runtime + '/lib') + ' timeout 4 ' + q(helper)
        raw = shell(command + ' /dev/dri/card0 54 568 1210 ' + q(path) + '; echo PRIMARY_STATUS:$?', timeout=8)
        result = result_marker(raw)
        after = primary_binding(shell('cat /sys/kernel/debug/dri/0/state'))
        verify_host()
        history.append(dict(before_fb=before, after_fb=after,
            stage='host-binding-changed' if result else json.loads(next(line for line in raw.splitlines() if line.startswith('{'))).get('stage')))
        if result and before == result['fb'] == after:
            ppm = output.with_suffix('.ppm')
            adb('pull', path, ppm)
            shell('rm -f ' + q(path))
            image = Image.open(ppm)
            assert image.size == (568, 1210) and image.mode == 'RGB'
            image = image.transpose(Image.Transpose.ROTATE_180)
            image.save(output)
            ppm.unlink()
            return image, dict(result, attempts=attempt + 1, logical_rotation=180,
                               scope='static MiniApp UI, not browser pixels or physical tearing')
        if result:
            shell('rm -f ' + q(path))
        # Avoid repeatedly sampling the opposite phase of a periodic flip.
        # Binding/pixel/sync requirements stay unchanged and retries are bounded.
        time.sleep(.037 + attempt * .013)
    raise AssertionError('MiniApp primary did not remain stable; no renderer screenshot fallback: ' + json.dumps(history))
