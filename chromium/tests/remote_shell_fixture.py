# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Host-only legacy ADB adapter for orchestration fixtures; never contacts devices."""
from dataclasses import dataclass
from functools import wraps
import re
import shlex


@dataclass(frozen=True)
class RemoteResult:
    output: str
    status: int


def decode_shell_frame(script):
    if not script.startswith('sh -c '):
        return script, None
    lexer = shlex.shlex(script, posix=True)
    lexer.whitespace_split = True
    prefix = [next(lexer, None) for _ in range(3)]
    if prefix[:2] != ['sh', '-c']:
        return script, None
    trailer = shlex.split(lexer.instream.read())
    if (len(trailer) != 6 or trailer[:3] != ['_pen_remote_status=$?', 'printf',
            '__PEN_REMOTE_EXIT_%s%s__=%d\\n'] or trailer[-1] != '$_pen_remote_status'):
        return script, None
    assert all(re.fullmatch(r'[a-f0-9]{16}', part) for part in trailer[3:5])
    return prefix[2], '__PEN_REMOTE_EXIT_' + ''.join(trailer[3:5]) + '__='


def legacy_transport(handler):
    """Decode an RPC, run the existing fixture, then frame its remote result."""
    @wraps(handler)
    def run(arguments, *args, **kwargs):
        marker = None
        if len(arguments) == 5 and arguments[3] == 'shell':
            command, marker = decode_shell_frame(arguments[4])
            arguments = [*arguments[:4], command]
        result = handler(arguments, *args, **kwargs)
        if marker is None:
            return result
        if not isinstance(result, RemoteResult):
            result = RemoteResult(result, 0)
        assert isinstance(result.output, str) and type(result.status) is int and 0 <= result.status <= 255
        return result.output + marker + str(result.status) + '\n'
    return run
