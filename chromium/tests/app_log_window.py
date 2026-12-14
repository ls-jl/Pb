# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded, non-consuming evidence window across firmware rename rotations."""
import hashlib
import re
import shlex

APP_LOG = '/userdata/applog/YD_PEN_APP.log'
MAX_BYTES = 2 * 1024 * 1024


class LogChanged(RuntimeError):
    pass


class AppLogWindow:
    def __init__(self, shell, path=APP_LOG):
        assert path.startswith('/') and '\0' not in path and '\n' not in path
        self.shell = shell
        self.paths = [path] + [path + '.' + str(index) for index in range(10)]
        for _ in range(3):
            try:
                first = self._inventory()[0]
                self.offset = first[2]
                self.anchor = self._bytes(0, max(0, self.offset - 256), min(256, self.offset))
                after = self._inventory()[0]
                if after[:2] != first[:2] or after[2] < self.offset:
                    raise LogChanged('App log rotated while capturing the cursor')
                self.identity = first[:2]
                self.record = dict(source_device=first[0], source_inode=first[1],
                    initial_offset=self.offset, anchor_sha256=hashlib.sha256(self.anchor).hexdigest(),
                    reads=0, maximum_rotation_depth=0, maximum_bytes=0,
                    scope='Bounded inode/prefix-verified rename rotation; no in-place truncation fallback or raw log retention')
                return
            except LogChanged:
                continue
        raise LogChanged('No stable initial app-log cursor')

    def _inventory(self):
        paths = ' '.join(shlex.quote(path) for path in self.paths)
        command = ('n=0; for p in ' + paths + '; do '
            'if [ -L "$p" ]; then m=link; else '
            'm=$(stat -c %d:%i:%s "$p" 2>/dev/null) || m=absent; fi; '
            'printf "%s=%s\\n" "$n" "$m"; n=$((n+1)); done')
        lines = self.shell(command).splitlines()
        assert len(lines) == len(self.paths), 'Incomplete app-log inventory'
        result = {}
        for index, line in enumerate(lines):
            key, value = line.split('=', 1)
            assert key == str(index), 'Ambiguous app-log inventory'
            if value == 'absent':
                continue
            assert re.fullmatch(r'[0-9]+:[0-9]+:[0-9]+', value), 'Unsafe app-log entry'
            row = tuple(map(int, value.split(':')))
            assert all(number < 2**63 for number in row) and row[1] > 0
            result[index] = row
        if 0 not in result:
            raise LogChanged('Current app log is unavailable')
        return result

    def _bytes(self, index, offset, length):
        assert 0 <= index < len(self.paths) and offset >= 0 and 0 <= length <= MAX_BYTES
        if not length:
            return b''
        # Hex preserves arbitrary byte boundaries/UTF-8 through old ADB shell CRLF.
        command = ('tail -c +' + str(offset + 1) + ' ' + shlex.quote(self.paths[index]) +
            ' 2>/dev/null | head -c ' + str(length) + ' | od -An -v -tx1')
        raw = self.shell(command)
        assert len(raw) <= length * 4 + 256 and re.fullmatch(r'[0-9a-fA-F\s]*', raw)
        value = bytes.fromhex(raw)
        if len(value) != length:
            raise LogChanged('App-log read was incomplete')
        return value

    def _read(self):
        before = self._inventory()
        sources = [index for index, row in before.items() if row[:2] == self.identity]
        if len(sources) != 1:
            raise LogChanged('App-log cursor disappeared or has ambiguous backing identity')
        depth = sources[0]
        if any(index not in before for index in range(depth + 1)):
            raise LogChanged('App-log rotation chain has a gap')
        if before[depth][2] < self.offset:
            raise LogChanged('App log was truncated in place')
        size = sum(before[index][2] for index in range(depth + 1)) - self.offset
        assert size <= MAX_BYTES, 'App-log evidence window exceeds capacity'
        if self._bytes(depth, self.offset - len(self.anchor), len(self.anchor)) != self.anchor:
            raise LogChanged('App-log prefix changed; never reset the cursor to zero')
        chunks = [self._bytes(index, self.offset if index == depth else 0,
            before[index][2] - (self.offset if index == depth else 0))
            for index in reversed(range(depth + 1))]
        after = self._inventory()
        if any(index not in after or after[index][:2] != before[index][:2] or
               after[index][2] < before[index][2] for index in range(depth + 1)):
            raise LogChanged('App-log names changed during evidence collection')
        self.record['reads'] += 1
        self.record['maximum_rotation_depth'] = max(self.record['maximum_rotation_depth'], depth)
        self.record['maximum_bytes'] = max(self.record['maximum_bytes'], size)
        # Only ASCII protocol evidence is matched. Replacement never creates an
        # ASCII request ID/message from a split or malformed UTF-8 sequence.
        return b''.join(chunks).decode('utf-8', errors='replace')

    def read(self):
        for attempt in range(3):
            try:
                return self._read()
            except LogChanged:
                if attempt == 2:
                    raise
