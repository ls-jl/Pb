# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 设备验收步骤及结果统计，不含外部网页、脚本片段及输入数据。
# Only Pb device trial sequencing and metrics, excluding external pages, embedded snippets and input data.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Host validation of immutable native fixture HTTP receipts, not an oracle shim."""
import hashlib
from pathlib import Path
import shlex
import subprocess
import tempfile
from urllib.parse import parse_qs, urlencode

import extension_runtime_trial as oracle

SOURCE = Path(__file__).with_name('extension_fixture_http.c')
ROOT = SOURCE.resolve().parents[2]


def build_helper(destination):
    """Called only after archive admission. No Ninja, device, or runtime rebuild."""
    source = SOURCE.read_bytes()
    binary = Path(destination) / 'extension-fixture-http'
    command = ['clang-18', '--target=aarch64-linux-gnu',
        '--sysroot=/srv/Pb-build/sdk/debian12-arm64', '-fuse-ld=lld-18',
        '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror', str(SOURCE), '-o', str(binary)]
    subprocess.run(command, check=True, timeout=30, stdin=subprocess.DEVNULL, capture_output=True)
    oracle.require(SOURCE.read_bytes() == source, 'Native fixture source changed during compile')
    abi = subprocess.run(['node', str(ROOT / 'scripts/verify_elf_abi.mjs'), str(binary), '--closure'],
        check=True, timeout=15, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    binary.chmod(0o700)
    return dict(source_sha256=hashlib.sha256(source).hexdigest(),
        binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        abi_verified=True, abi_receipt=abi.stdout.strip(), command=command)


def decode_receipts(raw):
    """Length-delimited stdout; JSON body newlines cannot forge another receipt."""
    data = raw.encode()
    result = {}
    while data != b'END':
        name, separator, data = data.partition(b'\n')
        oracle.require(separator and name in (b'page', b'challenge', b'proof') and
                       name.decode() not in result, 'Invalid native receipt framing')
        size, separator, data = data.partition(b'\n')
        size = size.strip()
        oracle.require(separator and size.isdigit() and 0 < int(size) <= 9216,
                       'Invalid native receipt size')
        count = int(size)
        oracle.require(len(data) > count and data[count:count + 1] == b'\n', 'Truncated native receipt')
        result[name.decode()] = data[:count].decode()
        data = data[count + 1:]
    return result


class DeviceLedger(oracle.Ledger):
    """Preserves the real Ledger's challenge digest and observed-origin checks."""
    def __init__(self, device):
        super().__init__()
        self.device = device
        self.targets = {}

    def issue(self, label, previous, value, count):
        nonce = super().issue(label, previous, value, count)
        phase = self.phases[nonce]
        target = oracle.PREFIX + 'page/' + nonce + '?' + urlencode(
            dict(run=self.run, nonce=nonce, marker=value))
        self.targets[nonce] = target
        with tempfile.TemporaryDirectory(prefix='pen-extension-phase-') as temporary:
            directory = Path(temporary) / nonce
            directory.mkdir(mode=0o700)
            (directory / 'page-target').write_text(target)
            (directory / 'challenge.json').write_text(oracle.compact(dict(challenge=phase['challenge'])))
            self.device.adb('push', directory, self.device.remote + '/bridge/' + nonce)
        return nonce

    def release(self, nonce):
        oracle.require(nonce in self.targets, 'Unknown native phase')
        path = self.device.remote + '/bridge/' + nonce
        self.device.sh(self.device.owned_root() + ' || exit 75\numask 077\n'
            'printf 1 > ' + shlex.quote(path + '/release.pending') + '\nmv ' +
            shlex.quote(path + '/release.pending') + ' ' + shlex.quote(path + '/release'))
        super().release(nonce)

    def import_receipts(self, nonce, receipts):
        phase = self.phases[nonce]
        target = self.targets[nonce]
        origin = 'chrome-extension://' + self.extension_id
        if 'page' in receipts:
            oracle.require(receipts['page'] == 'GET\n' + target + '\n', 'Native page request differs')
            if not phase['page_requests']:
                oracle.require(super().page(nonce, parse_qs(target.partition('?')[2])), 'Native page rejected')
        if 'challenge' in receipts:
            expected = 'POST\n' + oracle.PREFIX + 'challenge/' + nonce + '\n' + origin + '\n'
            oracle.require(receipts['challenge'] == expected, 'Native challenge origin/route differs')
            if not phase['challenge_served']:
                oracle.require(super().challenge(nonce, origin)[0] == 200, 'Native challenge was not released')
        if 'proof' in receipts:
            fields = receipts['proof'].split('\n', 4)
            oracle.require(len(fields) == 5 and fields[:3] ==
                ['POST', oracle.PREFIX + 'proof/' + nonce, origin] and
                fields[3].isdigit() and int(fields[3]) == len(fields[4].encode()) <= 8192,
                'Native proof HTTP framing/origin differs')
            payload = oracle.strict_json(fields[4])
            if phase['proof'] is None:
                status, _ = super().proof(nonce, fields[2], payload)
                oracle.require(status == 200, 'Native receipt failed host Ledger proof validation')
            else:
                oracle.require(payload == {key: value for key, value in phase['proof'].items()
                    if key != 'observed_origin'}, 'Immutable native proof changed')
        return receipts

    def capture(self, nonce, cleanup=False):
        oracle.require(nonce in self.targets, 'Unknown native phase')
        path = self.device.remote + '/bridge/' + nonce
        raw = self.device.sh(self.device.owned_root() + ' || exit 75\ncd ' + shlex.quote(path) + '''
for name in page challenge proof; do
 file="$name.receipt"
 if [ -f "$file" ] && [ ! -L "$file" ]; then
  size=$(wc -c < "$file"); test "$size" -le 9216 || exit 77
  printf '%s\n%s\n' "$name" "$size"; cat "$file"; printf '\n'
 fi
done
printf END''', cleanup=cleanup)
        return decode_receipts(raw)

    def observation(self, nonce):
        receipts = self.import_receipts(nonce, self.capture(nonce))
        return dict(super().observation(nonce), native_http_receipts=receipts,
                    native_http_receipts_host_validated=self.phases[nonce]['proof'] is not None)
