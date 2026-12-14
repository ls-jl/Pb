# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Checked text RPC for ADB transports which do not propagate remote exit codes."""
import re
import secrets
import shlex
import subprocess


class RemoteShellProtocolError(RuntimeError):
    def __init__(self, output):
        super().__init__('Missing, truncated or invalid remote command completion')
        self.output = output


def checked_shell(command, execute):
    """Execute once on the caller-selected device; preserve text or fail closed.

    execute receives a single wrapped shell command. This is for finite RPCs,
    not asynchronous READY/owner-tracked streaming processes or binary transfer.
    Error messages intentionally omit command/output bodies which may be private.
    """
    if not isinstance(command, str) or not command.strip() or '\0' in command:
        raise ValueError('A nonempty NUL-free shell command is required')
    token = secrets.token_hex(16)
    marker = '__PEN_REMOTE_EXIT_' + token + '__='
    # Process listings may echo this command. Only printf's output must contain
    # the complete marker, not the shell's argv or a /proc command-line read.
    wrapped = ('sh -c ' + shlex.quote(command) + '\n_pen_remote_status=$?\n'
               "printf '__PEN_REMOTE_EXIT_%s%s__=%d\\n' " + token[:16] + ' ' +
               token[16:] + ' "$_pen_remote_status"')
    redacted = ['adb', 'shell', '<redacted>']
    try:
        raw = execute(wrapped)
    except subprocess.CalledProcessError as error:
        raise subprocess.CalledProcessError(error.returncode, redacted,
                                            output=error.output, stderr=error.stderr) from None
    except subprocess.TimeoutExpired as error:
        raise subprocess.TimeoutExpired(redacted, error.timeout,
                                        output=error.output, stderr=error.stderr) from None
    if not isinstance(raw, str) or raw.count(marker) != 1:
        raise RemoteShellProtocolError(raw)
    output, _, terminal = raw.rpartition(marker)
    status = re.fullmatch(r'(0|[1-9][0-9]{0,2})\r?\n', terminal)
    if not status or int(status[1]) > 255:
        raise RemoteShellProtocolError(raw)
    output = output.replace('\r\n', '\n')
    if int(status[1]):
        raise subprocess.CalledProcessError(int(status[1]), redacted, output=output)
    return output
