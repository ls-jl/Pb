# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""One supervisor-owned PM operation, with replay-free host observation.

shell(command, timeout=seconds) must execute a checked text RPC, raising on
remote failure or transport loss. This module never creates a transport or
starts/stops a process. Reuse the SAME evidence on reconnect: every reentry is
read-only, including a request or Go never attempted by the initial call. Pending is a
cleanup prohibition, not a PM failure or a GPU-return deadline. Only matching
native joined evidence AND actual actor exit clear it, even on failed PM.
"""
import base64
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shlex
import subprocess
import sys
import time
import uuid

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/'chromium'))
from browser_pm_inputs import RECEIPT as PM_RECEIPT, verify_scope
from gpu_owner_inputs import STOCK_POLICY, SOURCE_MANIFEST, pins, source_pins
from gpu_module_trial import added_kernel_lines
from pm_device_evidence import kernel_faults, verify_callbacks, verify_deep_evidence
from remote_shell import RemoteShellProtocolError

OBSERVATION_SECONDS = 90
RPC_SECONDS = 10
POLL_INTERVAL = .25
DEVICE = '/sys/bus/platform/devices/ff320000.gpu'
SERIALS = {'MEB0400008900794': 'rockchip,rk3562-orange-v10',
           'MEA2300009007113': 'rockchip,rk3562-y02-v10'}
ORIGINALS = {'pm-test.original': '/sys/power/pm_test',
    'pm-print-times.original': '/sys/power/pm_print_times',
    'gpu-power-control.original': DEVICE+'/power/control', 'pm-state.original': '/sys/power/state'}
IDENTITY = ('runtime_root', 'browser_work', 'session', 'generation', 'owner_pid', 'owner_birth',
    'boot', 'trial', 'module_inode', 'pm_mode', 'supervisor_pid', 'supervisor_birth',
    'operation_dir', 'actor_pid', 'actor_birth', 'control_device', 'control_inode')
DEEP_IDENTITY = ('session', 'generation', 'owner_pid', 'owner_birth', 'boot', 'trial',
                 'module_inode', 'actor_pid', 'actor_birth')
TRANSPORT = (subprocess.CalledProcessError, subprocess.TimeoutExpired,
             RemoteShellProtocolError, ConnectionError, TimeoutError)
q = shlex.quote


class BrowserPmError(RuntimeError):
    """Inspect pending(evidence) before any caller cleanup, including on error."""


class BrowserPmPending(BrowserPmError):
    """Observation ended; this operation may still own kernel/probe resources."""


class BrowserPmFailed(BrowserPmError):
    """Failure with actual returned/joined proof; ordinary cleanup is permitted."""


def pending(evidence):
    row = evidence.get('browser_pm_operation')
    return bool(row and row.get('pending', True))


def cleanup_control(shell, row):
    """Explicit post-join resource cleanup, never part of run_actor reentry.

    The runner retains all raw records first, then calls this before uninstall.
    Only this operation's authenticated FIFO may be unlinked. An absent FIFO
    is idempotent with the same terminal proof. After any cleanup attempt, a
    present FIFO is rejected rather than risking a recreated/reused inode.
    This is neither GPU release authorization nor PM/hardware acceptance.
    """
    require(type(row) is dict and row.get('pending') is False and
        row.get('actor_exited') is True and row.get('supervisor_joined') is True,
        'FIFO cleanup requires actual actor return and native join')
    identity = row.get('identity')
    require(type(identity) is dict and set(identity) == set(IDENTITY) and
        all(type(value) is str for value in identity.values()), 'Missing authenticated control identity')
    work, runtime, operation_path = (path(row[key]) for key in ('work','runtime','operation_dir'))
    require(not (work == runtime or work.startswith(runtime+'/') or runtime.startswith(work+'/')),
        'FIFO cleanup cannot target the runtime root')
    require(re.fullmatch('[0-9a-f]{32}', row['operation']) and
        operation_path == work+'/pm-'+row['operation'] and row['mode'] in ('devices','deep'),
        'FIFO cleanup must target its unique direct work child')
    actor = row['actor']
    require(type(actor) is dict and set(actor) == {'pid','birth'} and
        all(identity[key] == value for key,value in expected_identity(row, actor).items()),
        'Stale cleanup operation/actor identity')
    for key in ('actor_pid','actor_birth','owner_pid','owner_birth','supervisor_pid',
            'supervisor_birth','generation','control_device','control_inode'):
        number(identity[key])
    code = row.get('join_code')
    require(type(code) is int and 0 <= code <= 255, 'Missing actual native joined status')
    proof = digest(json.dumps(dict(identity=identity, operation=row['operation'], join_code=code),
        sort_keys=True, separators=(',', ':')).encode('ascii'))
    previous = row.get('control_cleanup')
    require(previous is None or (type(previous) is dict and previous.get('proof_sha256') == proof),
        'FIFO cleanup terminal proof changed')
    committed = (''.join(key+'='+identity[key]+'\n' for key in IDENTITY)+'originals=committed\n').encode('ascii')
    metadata = '0:600:1:'+identity['control_device']+':'+identity['control_inode']
    script = ('set -eu\nw='+q(work)+'\no="$w"/'+q('pm-'+row['operation'])+'\n'
        'test "$(cat /proc/sys/kernel/random/boot_id)" = '+q(identity['boot'])+'\n'
        'private_dir(){ test -d "$1"\ntest ! -L "$1"\n'
        'test "$(readlink -f "$1")" = "$1"\ntest "$(stat -c "%u:%a" "$1")" = "0:700"\n}\n'
        'private_dir "$w"\nprivate_dir "$o"\nexec 4< "$o"\nd=/proc/$$/fd/4\n'
        'test -d "$d"\ntest "$(stat -Lc "%u:%a" "$d")" = "0:700"\n'
        'test "$(stat -c "%d:%i" "$o")" = "$(stat -Lc "%d:%i" "$d")"\n'
        'p="$d/pm-device-control"\ntest ! -L "$p"\n'
        'if test ! -e "$p"; then printf "ABSENT\\n"; exit 0; fi\n'
        'test '+('1' if previous is None else '0')+' = 1\n'
        'test -p "$p"\ntest "$(stat -c "%u:%a:%h:%d:%i" "$p")" = '+q(metadata)+'\n'
        'e="$d/pm-original-ready"\ntest -f "$e"\ntest ! -L "$e"\n'
        'case "$(stat -c "%u:%a:%h:%d:%i" "$e")" in 0:600:1:*) ;; *) exit 1;; esac\n'
        'h=$(sha256sum "$e")\ntest "${h%% *}" = '+q(digest(committed))+'\n'
        'private_dir "$w"\nprivate_dir "$o"\n'
        'test "$(stat -c "%d:%i" "$o")" = "$(stat -Lc "%d:%i" "$d")"\n'
        'test ! -L "$p"\ntest -p "$p"\n'
        'test "$(stat -c "%u:%a:%h:%d:%i" "$p")" = '+q(metadata)+'\n'
        'unlink "$p"\ntest ! -e "$p"\ntest ! -L "$p"\nprintf "REMOVED\\n"')
    result = dict(path=operation_path+'/pm-device-control', proof_sha256=proof,
        outcome='attempted', resource_only=True)
    row['control_cleanup'] = result
    response = Remote(shell).call('cleanup-control', [operation_path], script)
    require(response in ('REMOVED','ABSENT'), 'Unproven FIFO cleanup response')
    result['outcome'] = response.lower()
    return result


def require(condition, message):
    if not condition:
        raise BrowserPmError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def b64(data):
    return base64.b64encode(data).decode('ascii')


def un64(text):
    return base64.b64decode(''.join(text.split()), validate=True)


def targets():
    source = (PROJECT/'chromium/runtime/pen-gpu-stock-profile.h').read_text()
    rows = re.findall(r'\{"(rockchip,rk3562-(?:orange|y02)-v10)","([0-9a-f]{64})",(true|false)\}', source)
    require(len(rows) == 2, 'Normal measured target profile changed')
    return {serial: dict(compatible=compatible, boot=boot, enabled=enabled == 'true')
        for serial, expected in SERIALS.items() for compatible, boot, enabled in rows if compatible == expected}


def path(value):
    require(type(value) is str and value.startswith('/') and value != '/' and
        str(PurePosixPath(value)) == value and '..' not in PurePosixPath(value).parts and
        all(32 <= ord(c) < 127 for c in value), 'Noncanonical PM path')
    return value


def number(value, maximum=2**64-1):
    require(type(value) is str and re.fullmatch('[1-9][0-9]*', value) and int(value) <= maximum,
        'Invalid positive PM identity number')
    return value


def fields(raw, keys=None):
    require(type(raw) is bytes and 0 < len(raw) <= 65536 and raw.endswith(b'\n') and
        b'\0' not in raw and b'\r' not in raw, 'Malformed private PM record')
    result = {}
    for line in raw.decode('ascii').splitlines():
        key, separator, value = line.partition('=')
        require(separator and key and key not in result, 'Duplicate/malformed PM field')
        result[key] = value
    require(keys is None or set(result) == set(keys), 'Unexpected PM record fields')
    return result


def journal(raw):
    require(raw.startswith(b'[owner]\n'), 'Not an owner journal')
    return fields(raw[len(b'[owner]\n'):], ('version', 'boot', 'session', 'generation', 'pid', 'birth',
        'trial', 'phase', 'operation', 'borrowed', 'uncertain', 'reason', 'module0', 'module1', 'module2'))


def process(raw, expected_pid):
    text = raw.decode('ascii'); head, separator, tail = text.rpartition(') ')
    words = tail.split()
    require(separator and head.split(' (', 1)[0] == expected_pid and len(words) >= 20,
        'Malformed process stat')
    require(words[0] in ('R', 'S', 'D', 'Z', 'X', 'T', 't', 'I', 'W', 'P'), 'Unknown process state')
    return dict(pid=expected_pid, state=words[0], parent=number(words[1], 2**31-1),
        group=number(words[2], 2**31-1), birth=number(words[19]))


def process_check(stamp, executable):
    """Call the shared identity check defined inside the single Go transaction."""
    values = [number(stamp[key], 2**64-1 if key == 'birth' else 2**31-1)
        for key in ('pid','birth','parent','group')]
    return 'c '+' '.join(q(value) for value in (*values, executable))+'\n'


class Remote:
    """Narrow checked-shell boundary. Base64 preserves original record bytes."""
    def __init__(self, shell):
        self.shell = shell

    def call(self, kind, args, script):
        # Auditable command roles also identify the explicit IO boundary in tests.
        command = '# browser-pm '+kind+''.join(' '+q(str(arg)) for arg in args)+'\n'+script
        value = self.shell(command, timeout=RPC_SECONDS)
        require(type(value) is str, 'PM shell must return checked text')
        return value.strip()

    def read(self, name):
        return un64(self.call('read', [name], 'set -eu\nbase64 '+q(name)))

    def private(self, name, *, optional=False, private=True):
        script = ('set -eu\np='+q(name)+'\n'
            'if test ! -e "$p" && test ! -L "$p"; then printf "ABSENT\\n"; exit 0; fi\n'
            'test -f "$p" && test ! -L "$p"\nexec 3< "$p"\n'
            'before=$(stat -Lc "%d:%i:%s:%Y:%Z:%h:%u:%a" /proc/$$/fd/3)\n'
            'test "$before" = "$(stat -c "%d:%i:%s:%Y:%Z:%h:%u:%a" "$p")"\n'
            'body=$(base64 /proc/$$/fd/3)\n'
            'test "$before" = "$(stat -Lc "%d:%i:%s:%Y:%Z:%h:%u:%a" /proc/$$/fd/3)"\n'
            'test "$before" = "$(stat -c "%d:%i:%s:%Y:%Z:%h:%u:%a" "$p")"\n'
            'stat -Lc "%u:%a:%h:%d:%i" /proc/$$/fd/3\nprintf "%s\\n" "$body"\n')
        value = self.call('private', [name], script)
        if value == 'ABSENT':
            require(optional, 'Missing private PM record: '+name)
            return None
        meta, separator, payload = value.partition('\n')
        parts = meta.split(':')
        require(separator and len(parts) == 5 and all(re.fullmatch('[0-9]+', p) for p in parts),
            'Malformed private PM file metadata')
        uid, mode, links, device, inode = parts
        require(uid == '0' and links == '1' and (mode == '600' if private else not int(mode, 8) & 0o022),
            'Unsafe PM record ownership/mode/link')
        data = un64(payload)
        require(len(data) <= 16*1024**2, 'Oversized PM record')
        return data

    def directory(self, name):
        value = self.call('directory', [name], 'set -eu\np='+q(name)+'\n'
            'test -d "$p" && test ! -L "$p" && test "$(readlink -f "$p")" = "$p"\n'
            'stat -c "%u:%a:%d:%i" "$p"')
        parts = value.split(':')
        require(len(parts) == 4 and parts[:2] == ['0', '700'] and all(p.isdecimal() for p in parts),
            'Unsafe private PM directory')
        return ':'.join(parts[2:])

    def scalar(self, key):
        return self.call('scalar', [key], {'uid':'id -u', 'machine':'uname -m', 'kernel':'uname -r'}[key])

    def link(self, name):
        return self.call('link', [name], 'set -eu\nreadlink '+('-f ' if name.endswith('/driver/module') else '')+q(name))

    def hash(self, name):
        value = self.call('hash', [name], 'set -eu\nsha256sum '+q(name))
        value = value.split()[0]
        require(re.fullmatch('[0-9a-f]{64}', value), 'Malformed remote digest')
        return value

    def process(self, pid):
        number(pid, 2**31-1)
        value = self.call('process', [pid], 'set -eu\n'
            f'if test ! -d /proc/{pid}; then printf "ABSENT\\n"; else base64 /proc/{pid}/stat; fi')
        return None if value == 'ABSENT' else process(un64(value), pid)

    def kernel(self):
        return un64(self.call('dmesg', [], 'set -eu\nraw=$(dmesg)\nprintf "%s\\n" "$raw" | base64'))


def save(output, operation, name, data):
    """Never rewrite a receipt, original setting, or earlier captured evidence."""
    target = output/(operation+'-'+name)
    if target.exists() or target.is_symlink():
        require(not target.is_symlink() and target.read_bytes() == data, 'Changed immutable PM evidence: '+name)
        return
    fd = os.open(target, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data)


def snapshot(remote, mode):
    result = dict(boot=remote.read('/proc/sys/kernel/random/boot_id').decode().strip(),
        settings={name:b64(remote.read(source)) for name,source in ORIGINALS.items()},
        stats=[int(remote.read('/sys/power/suspend_stats/'+name)) for name in ('success', 'fail')])
    require(all(value >= 0 for value in result['stats']), 'Invalid PM counters')
    if mode == 'deep':
        require(remote.read('/sys/class/rtc/rtc0/name') == b'rk808-rtc rk808-rtc\n' and
            remote.read('/sys/class/rtc/rtc0/device/power/wakeup') == b'enabled\n', 'Unqualified deep RTC')
        result.update(mem_sleep=b64(remote.read('/sys/power/mem_sleep')),
            wakealarm=b64(remote.read('/sys/class/rtc/rtc0/wakealarm')))
        rtc = {}
        for line in remote.read('/proc/driver/rtc').decode('ascii').splitlines():
            key, separator, value = line.partition(':')
            if key.strip() in ('alrm_time', 'alrm_date', 'alarm_IRQ', 'alrm_pending'):
                require(separator and key.strip() not in rtc, 'Malformed RTC alarm observation')
                rtc[key.strip()] = value.strip()
        require(set(rtc) == {'alrm_time', 'alrm_date', 'alarm_IRQ', 'alrm_pending'} and
            rtc['alarm_IRQ'] == rtc['alrm_pending'] == 'no', 'RTC alarm not idle or unreadable')
        result['rtc'] = rtc
    return result


def admit(remote, runtime, work, owner, session, mode, serial):
    require(serial in SERIALS and mode in ('devices', 'deep'), 'Measured Orange/Y02 PM only')
    path(runtime);path(work)
    require(not (runtime == work or runtime.startswith(work+'/') or work.startswith(runtime+'/')), 'Runtime/work overlap')
    require(re.fullmatch('[0-9a-f]{32}', session), 'Invalid session')
    remote.directory(work)
    require([remote.scalar(k) for k in ('uid','machine','kernel')] == ['0','aarch64','5.10.160'], 'Unmeasured host/kernel')
    target = targets()[serial]
    compatibles = remote.read('/sys/firmware/devicetree/base/compatible')
    require(compatibles.endswith(b'\0'), 'Malformed board identity')
    boards = compatibles.decode('ascii').split('\0')[:-1]
    require(boards.count(target['compatible']) == 1 and
        not any(board in set(SERIALS.values())|{'rockchip,rk3562-y07-v10'}
            for board in boards if board != target['compatible']), 'Wrong/ambiguous measured board')
    dt = remote.read('/sys/firmware/devicetree/base/gpu@ff320000/status')
    require(dt in ((b'okay\0', b'ok\0') if target['enabled'] else (b'disabled\0',)), 'Measured DT shape changed')
    slots = re.findall(r'(?:^|\s)androidboot.slot_suffix=(\S+)', remote.read('/proc/cmdline').decode())
    require(len(slots) == 1 and slots[0] in ('_a','_b') and
        remote.hash('/dev/block/by-name/boot'+slots[0]) == target['boot'], 'Unmeasured boot image')
    for name, expected in (('runtime-capabilities', b'gpu-private\n'), ('browser-pm-protocol', b'pm-child-v1\n'),
            ('gpu-owner-protocol', b'native-v1\n'), ('gpu-kernel-policy', (STOCK_POLICY+'\n').encode())):
        require(remote.private(runtime+'/'+name, private=False) == expected, 'Wrong runtime PM capability')
    manifest = json.loads(remote.private(runtime+'/runtime-manifest.json', private=False))
    verify_scope(manifest)
    descriptor = manifest['browser_pm_diagnostic']
    require(descriptor['protocol'] == 'pm-child-v1' and descriptor['path'] == 'libexec/pm-device-test' and
        descriptor['receipt_path'] == PM_RECEIPT, 'Wrong packaged PM descriptor')
    receipt = remote.private(runtime+'/'+PM_RECEIPT, private=False)
    require(digest(receipt) == descriptor['receipt_sha256'] and
        json.loads(receipt)['sha256'] == descriptor['binary_sha256'] == remote.hash(runtime+'/libexec/pm-device-test'),
        'Changed packaged actor or original build receipt')
    require(remote.hash(runtime+'/'+SOURCE_MANIFEST) == source_pins()['manifest_sha256'], 'Wrong normal source manifest')
    raw = remote.private(work+'/gpu-owner-state')
    require(journal(raw) == owner and owner['version'] == '1' and owner['session'] == session and
        owner['phase'] == 'ready' and owner['reason'] == 'stock-admitted' and owner['borrowed'] == '0' and
        owner['uncertain'] == '0' and owner['operation'] == '-1', 'Not the normal owned ready generation')
    number(owner['pid'], 2**31-1);number(owner['birth']);number(owner['generation'], 2**32-1)
    require(re.fullmatch('[0-9a-f]{16}', owner['trial']) and str(uuid.UUID(owner['boot'])) == owner['boot'], 'Malformed owner identity')
    require(remote.private(work+'/browser-session') == session.encode() and remote.private(work+'/gpu-owner-ready') ==
        '\n'.join((session,owner['generation'],owner['pid'],'gpu')).encode(), 'Stale session/owner ACK')
    owner_stamp = remote.process(owner['pid'])
    require(owner_stamp and owner_stamp['birth'] == owner['birth'] and owner_stamp['group'] == owner['pid'] and
        owner_stamp['state'] not in ('Z','X','T','t') and
        remote.link('/proc/'+owner['pid']+'/exe') == runtime+'/libexec/pen-gpu-owner', 'Wrong owner process')
    supervisor = remote.process(owner_stamp['parent'])
    require(supervisor and supervisor['state'] not in ('Z','X','T','t') and
        remote.link('/proc/'+supervisor['pid']+'/exe') == runtime+'/browser-supervisor', 'Wrong native supervisor')
    for index, (name, pin) in enumerate(pins().items()):
        identity = owner['module'+str(index)].split(':')
        require(len(identity) == 4 and identity[0] == pin['sha256'] and identity[3] == pin['note_sha256'], 'Not normal module pins')
        number(identity[1]);number(identity[2])
        actual = remote.call('module', [name[:-3]], 'set -eu\nstat -Lc "%d:%i" '+q('/sys/module/'+name[:-3]))
        require(actual == ':'.join(identity[1:3]) and remote.hash(runtime+'/gpu/modules/5.10.160/'+name) == pin['sha256'] and
            remote.hash('/sys/module/'+name[:-3]+'/notes/.note.gnu.build-id') == pin['note_sha256'], 'Changed actual normal module')
    require(remote.link(DEVICE+'/driver/module') == '/sys/module/bifrost_kbase' and
        remote.call('binding', [], 'set -eu\ncat '+q(DEVICE+'/driver_override')) == 'pen-mali-'+owner['trial'] and
        remote.call('node', [], 'set -eu\ntest -c /dev/mali0\nprintf "CHAR\\n"') == 'CHAR', 'Wrong bound GPU')
    before = snapshot(remote, mode)
    require(before['boot'] == owner['boot'] and b'[none]' in un64(before['settings']['pm-test.original']) and
        un64(before['settings']['pm-print-times.original']).strip() in (b'0',b'1') and
        un64(before['settings']['gpu-power-control.original']).strip() in (b'auto',b'on') and
        b'mem' in un64(before['settings']['pm-state.original']).split(), 'Unsafe original PM state')
    if mode == 'deep':require(b'[deep]' in un64(before['mem_sleep']), 'Deep not selected')
    require(remote.private(work+'/gpu-owner-state') == raw, 'Owner changed during admission')
    return dict(owner_stamp=owner_stamp, supervisor=supervisor, owner_raw=b64(raw), before=before,
        before_log=b64(remote.private(work+'/chromium.log')), before_kernel=b64(remote.kernel()), receipt=b64(receipt))


def request(remote, row):
    work, operation = row['work'], row['operation']
    raw = ('version=1\nsession='+row['session']+'\ngeneration='+row['owner']['generation']+
        '\noperation='+operation+'\nmode='+row['mode']+'\n').encode()
    row['request'] = b64(raw)
    target = work+'/browser-pm.request'
    claim = work+'/.browser-pm-'+operation+'.claim'
    temporary = claim+'/request.tmp'
    script = ('set -eu\numask 077\ntest ! -e '+q(row['operation_dir'])+'\ntest ! -L '+q(row['operation_dir'])+'\n'
        'test ! -e '+q(target)+'\ntest ! -L '+q(target)+'\n'
        'mkdir '+q(claim)+'\n'
        '(set -C; printf %s '+q(b64(raw))+' | base64 -d > '+q(temporary)+')\n'
        'chmod 0600 '+q(temporary)+'\n'
        'ln -T '+q(temporary)+' '+q(target)+'\n'
        'rm '+q(temporary)+'\nprintf "REQUESTED\\n"')
    # ln without -f atomically refuses an existing destination; -T also refuses
    # directories and directory symlinks instead of creating a file inside one.
    # Record intent BEFORE the RPC. Even a lost acknowledgement is never replayed.
    row['request_attempted'] = True
    row['request_acknowledged'] = remote.call('request', [work, operation, b64(raw)], script) == 'REQUESTED'


def expected_identity(row, actor):
    owner, supervisor = row['owner'], row['supervisor']
    return dict(runtime_root=row['runtime'], browser_work=row['work'], session=row['session'],
        generation=owner['generation'], owner_pid=owner['pid'], owner_birth=owner['birth'],
        boot=owner['boot'], trial=owner['trial'], module_inode=owner['module2'].split(':')[2],
        pm_mode=row['mode'], supervisor_pid=supervisor['pid'], supervisor_birth=supervisor['birth'],
        operation_dir=row['operation_dir'], actor_pid=actor['pid'], actor_birth=actor['birth'])


def logs(row, raw):
    before = un64(row['before_log'])
    require(raw.startswith(before), 'Supervisor log continuity lost')
    selected = []
    pattern = (r'Pen PM child: session=([0-9a-f]{32}) generation=([1-9][0-9]*) operation=([0-9a-f]{32}) '
        r'mode=(devices|deep) actor=([1-9][0-9]*) birth=(0|[1-9][0-9]*) phase=([^ ]+) code=(-?[0-9]+) '
        r'joined=([01]) wait_unproven=([01])')
    for line in raw[len(before):].decode('utf-8').splitlines():
        match = re.fullmatch(pattern, line)
        if match and match.groups()[:4] == (row['session'], row['owner']['generation'], row['operation'], row['mode']):
            selected.append(dict(pid=match[5], birth=match[6], phase=match[7], code=int(match[8]), joined=match[9]))
    spawned = [entry for entry in selected if entry['phase'] == 'spawned']
    require(len(spawned) <= 1, 'Duplicate actor spawn')
    if spawned:
        identity = {key:spawned[0][key] for key in ('pid','birth')}
        require('actor' not in row or row['actor'] == identity, 'Actor identity changed in supervisor log')
        row['actor'] = identity
    joined = [entry for entry in selected if entry['phase'] == 'joined']
    require(len(joined) <= 1, 'Duplicate native PM join')
    if joined:
        require(spawned and joined[0]['joined'] == '1' and
            all(joined[0][key] == row['actor'][key] for key in ('pid','birth')) and
            0 <= joined[0]['code'] <= 255, 'Stale/malformed native PM join')
        row['join_code'] = joined[0]['code']
        row['supervisor_joined'] = True
    if 'actor' in row:
        return row['actor']
    return None


def ready(remote, row, output, actor):
    number(actor['birth'])  # Unknown native birth=0 is return evidence only.
    raw = remote.private(row['operation_dir']+'/pm-device-test-ready', optional=True)
    if raw is None:return None
    value = fields(raw, (*IDENTITY, 'phase'))
    require(all(value[key] == expected for key,expected in expected_identity(row, actor).items()), 'Stale PM ready identity')
    require(value['phase'] in ('ready','running','preflight','complete','not-run'), 'Unknown actor phase')
    number(value['control_device']);number(value['control_inode'])
    identity = {key:value[key] for key in IDENTITY}
    require('identity' not in row or row['identity'] == identity, 'Actor control identity changed')
    row['identity'] = identity
    committed = remote.private(row['operation_dir']+'/pm-original-ready')
    require(fields(committed, (*IDENTITY, 'originals')) == dict(identity, originals='committed'), 'Stale/uncommitted original evidence')
    save(output, row['operation'], 'pm-original-ready', committed)
    for name, expected in row['before']['settings'].items():
        data = remote.private(row['operation_dir']+'/'+name)
        require(b64(data) == expected, 'PM original setting differs from admission')
        save(output, row['operation'], name, data)
    if row['mode'] == 'deep':
        data = remote.private(row['operation_dir']+'/mem-sleep.original')
        require(b64(data) == row['before']['mem_sleep'], 'Stale original sleep selector')
        save(output,row['operation'],'mem-sleep.original',data)
        data = remote.private(row['operation_dir']+'/rtc-original.json')
        alarm = json.loads(data);rtc = row['before']['rtc']
        epoch = int(datetime.datetime.strptime(rtc['alrm_date']+' '+rtc['alrm_time'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=datetime.timezone.utc).timestamp())
        require(type(alarm) is dict and set(alarm) == {'at','enabled','pending'} and type(alarm['at']) is int and
            alarm['at'] == epoch and alarm['enabled'] is False and alarm['pending'] is False, 'Stale original RTC alarm')
        save(output,row['operation'],'rtc-original.json',data)
    return raw, value


def go(remote, row, raw_ready):
    identity, actor = row['identity'], row['actor']
    number(actor['birth'])
    stamp = remote.process(actor['pid'])
    require(stamp and stamp['birth'] == actor['birth'] and stamp['parent'] == row['supervisor']['pid'] and
        stamp['group'] == actor['pid'] and stamp['state'] not in ('Z','X','T','t'), 'Actor not live/owned before Go')
    require(remote.link('/proc/'+actor['pid']+'/exe') == row['runtime']+'/libexec/pm-device-test', 'Wrong actor executable')
    directory = remote.directory(row['operation_dir'])
    owner = row['owner'];supervisor = row['supervisor']
    operation = PurePosixPath(row['operation_dir']).name
    require(re.fullmatch('pm-[0-9a-f]{32}', operation) and row['operation_dir'] == row['work']+'/'+operation,
        'Go operation must be its unique direct work child')
    # Keep authentication and the one write in one RPC. Hashes bind exact file
    # bytes, including terminal LF; short aliases avoid Android's shell limit.
    script = ('set -eu\numask 077\nr='+q(row['runtime'])+'\nw='+q(row['work'])+'\no="$w"/'+q(operation)+'\n'
        'p=/proc\nd=/proc/$$/fd/4\nf=/proc/$$/fd/3\n'
        'h(){ v=$(sha256sum "$1"); test "${v%% *}" = "$2"; }\n'
        'c(){ n=$1; b=$2; u=$3; g=$4; e=$5\n'
        's=$(cat "$p/$n/stat")\ntest "${s%% *}" = "$n"\n'
        't=${s##*) }\nset -- $t\ntest "$#" -ge 20\n'
        'case "$1" in Z|X|T|t) exit 1;; esac\n'
        'test "$2:$3" = "$u:$g"\nshift 19\ntest "$1" = "$b"\n'
        'test "$(readlink "$p/$n/exe")" = "$r/$e"\n}\n'+
        process_check(supervisor, 'browser-supervisor')+
        process_check(row['owner_stamp'], 'libexec/pen-gpu-owner')+
        process_check(stamp, 'libexec/pm-device-test')+
        'test "$(cat "$p/sys/kernel/random/boot_id")" = '+q(owner['boot'])+'\n'
        'h "$w/gpu-owner-state" '+q(digest(un64(row['owner_raw'])))+'\n'
        'test "$(readlink -f "$o")" = "$o"\nexec 4< "$o"\n'
        'test "$(stat -Lc "%d:%i" "$d")" = '+q(directory)+'\n'
        'h "$d/pm-device-test-ready" '+q(digest(raw_ready))+'\n'
        'control="$d/pm-device-control"\ntest -p "$control"\ntest ! -L "$control"\nexec 3<> "$control"\n'
        'test "$(stat -Lc "%u:%a:%h:%d:%i" "$f")" = '+q('0:600:1:'+identity['control_device']+':'+identity['control_inode'])+'\n'+
        process_check(stamp, 'libexec/pm-device-test')+
        "printf 'go\\n' >&3\nexec 3>&-\nprintf 'GO_WRITTEN\\n'")
    row['go_attempted'] = True
    row['go_acknowledged'] = remote.call('go', [row['operation_dir']], script) == 'GO_WRITTEN'


def result_record(raw, identity, terminal, *, phase=True):
    lines = raw.splitlines(keepends=True)
    require(len(lines) >= 2, 'Malformed actor result')
    value = fields(b''.join(lines[:-1]), (*IDENTITY, 'phase') if phase else IDENTITY)
    require(all(value[key] == identity[key] for key in IDENTITY) and
        (not phase or value['phase'] in ('complete','not-run')), 'Stale result identity/phase')
    match = re.fullmatch(terminal, lines[-1].decode('ascii'))
    require(match is not None, 'Malformed actual actor result')
    return value, match


def finish(remote, row, output):
    """Only called after resource return. Failure capture is forbidden before it."""
    require(not row['pending'], 'Cannot capture failure while PM is pending')
    row['status'] = 'returned'
    try:
        after = snapshot(remote, row['mode']);row['after'] = after
        kernel = remote.kernel();save(output,row['operation'],'dmesg-after.txt',kernel)
        lines = added_kernel_lines(un64(row['before_kernel']).decode(),kernel.decode())
        row['kernel_added'] = lines
        require(not row.get('record_error'), row.get('record_error'))
        require('identity' in row, 'Actor returned without committed ready/original identity')
        identity = row['identity']
        data = remote.private(row['operation_dir']+'/pm-device-test-result')
        save(output,row['operation'],'pm-device-test-result',data)
        value, match = result_record(data, identity,
            r'PM_DEVICE_TEST attempted=([01]) kernel_returned=([01]) restored=([01]) probe_returned=([01])\n')
        row['result'] = dict(phase=value['phase'], **dict(zip(('attempted','kernel_returned','restored','probe_returned'),
            (bit == '1' for bit in match.groups()))))
        require(after['boot'] == row['before']['boot'] and after['settings'] == row['before']['settings'], 'PM boot/settings not restored')
        require(not kernel_faults(lines), 'New kernel PM/GPU fault')
        require(row['go_attempted'] and row['join_code'] == 0 and value['phase'] == 'complete' and
            all(row['result'][key] for key in ('attempted','kernel_returned','restored','probe_returned')), 'PM failed or cancelled after actual return')
        if row['mode'] == 'deep':
            require(all(after[key] == row['before'][key] for key in ('mem_sleep','wakealarm','rtc')), 'Deep RTC/sleep settings not restored')
            raw = remote.private(row['operation_dir']+'/pm-device-preflight-result')
            save(output,row['operation'],'pm-device-preflight-result',raw)
            _, match = result_record(raw, identity, r'RTC_PREFLIGHT fired=([01]) restored=([01])\n', phase=False)
            # Preflight has identity but no phase in the actual C++ protocol.
            require(match.groups() == ('1','1'), 'Actual awake RTC preflight failed')
            data = remote.private(row['operation_dir']+'/pm-device-deep-result.json')
            save(output,row['operation'],'pm-device-deep-result.json',data)
            deep = json.loads(data)
            keys = ('attempted','kernel_returned','restored','rtc_fired','suspended_ns')
            require(set(deep) == set(DEEP_IDENTITY)|set(keys) and
                all(deep[key] == identity[key] for key in DEEP_IDENTITY), 'Stale deep result identity')
            row['kernel_evidence'] = verify_deep_evidence(lines, row['owner']['trial'],
                {key:deep[key] for key in keys}, tuple(row['before']['stats']), tuple(after['stats']))
        else:
            require(after['stats'][1] == row['before']['stats'][1], 'New kernel suspend failure')
            row['kernel_evidence'] = verify_callbacks(lines, row['owner']['trial'], 'devices')
        row.update(status='verified', verified=True)
        return row
    except Exception as error:
        row.update(status='failed-returned', verified=False, failure=str(error))
        raise BrowserPmFailed(str(error)) from error


def run_actor(shell, runtime, work, native_owner, session, mode, serial, output, evidence):
    """Request once, Go once, observe only on reconnect; never stop/unload/kill.

    Returns evidence['browser_pm_operation'] on verified success. Raises
    BrowserPmPending at the finite HOST observation deadline, BrowserPmFailed
    for returned failures, or BrowserPmError for unsafe evidence. Call pending
    on EVERY error before runner cleanup. No return value grants hardware,
    retained-context, page, DRM, driver or public-release acceptance.
    """
    remote = Remote(shell);output = Path(output).absolute()
    context = dict(runtime=runtime, work=work, owner=dict(native_owner), session=session, mode=mode, serial=serial)
    row = evidence.get('browser_pm_operation')
    may_mutate = row is None
    if row is None:
        admission = admit(remote, **dict(runtime=runtime, work=work, owner=native_owner, session=session, mode=mode, serial=serial))
        operation = secrets.token_hex(16)
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(output.resolve(strict=True) == output, 'Linked PM output directory')
        row = dict(context, **admission, operation=operation, operation_dir=work+'/pm-'+operation,
            pending=True, status='requesting', request_attempted=False, request_acknowledged=False,
            go_attempted=False, go_acknowledged=False, actor_exited=False, supervisor_joined=False,
            verified=False, hardware_accepted=False, mutation_authority='initial-call-only')
        evidence['browser_pm_operation'] = row
        for name, data in (('dmesg-before.txt',row['before_kernel']), ('supervisor-before.log',row['before_log']),
                ('PM-ACTOR-BUILD.json',row['receipt'])):
            save(output,operation,name,un64(data))
    else:
        require(all(row.get(key) == value for key,value in context.items()), 'Cannot replace/rebind pending PM operation')
        if row['status'] == 'verified':return row
        if not row['pending']:raise BrowserPmFailed(row.get('failure','Returned PM failure'))
    deadline = time.monotonic()+OBSERVATION_SECONDS
    try:
        if may_mutate and not row['request_attempted']:
            try:request(remote,row)
            except TRANSPORT as error:row['observation_error'] = type(error).__name__
        while time.monotonic() < deadline:
            try:
                require(remote.read('/proc/sys/kernel/random/boot_id').decode().strip() == native_owner['boot'], 'Boot changed during PM observation')
                log = remote.private(work+'/chromium.log')
                actor = logs(row,log)
                if actor:
                    observed = remote.process(actor['pid'])
                    if actor['birth'] == '0':
                        # This optional pre-join observation is return evidence
                        # only. It must never replace the unknown spawn birth
                        # for ready validation or mutation authorization.
                        if (observed and not row['supervisor_joined'] and
                            observed['parent'] == row['supervisor']['pid'] and observed['group'] == actor['pid']):
                            prior = row.setdefault('unknown_birth_observed', observed['birth'])
                            require(prior == observed['birth'], 'Unknown-birth actor changed before native join')
                        row['actor_exited'] = observed is None or bool(row['supervisor_joined'] and
                            row.get('unknown_birth_observed') and observed['birth'] != row['unknown_birth_observed'])
                    elif observed and observed['birth'] == actor['birth']:
                        require(observed['parent'] == row['supervisor']['pid'] and observed['group'] == actor['pid'], 'Actor parent/group changed')
                        row['actor_exited'] = observed['state'] in ('Z','X')
                    else:
                        require(row['supervisor_joined'], 'Actor disappeared/replaced without native join proof')
                        row['actor_exited'] = True
                    if row['actor_exited'] and row['supervisor_joined']:
                        row['pending'] = False
                        save(output,row['operation'],'supervisor-joined.log',log)
                    if not row['pending']:
                        try:ready(remote,row,output,actor)
                        except Exception as error:row['record_error'] = str(error)
                        return finish(remote,row,output)
                    observed_ready = None if actor['birth'] == '0' else ready(remote,row,output,actor)
                    if observed_ready:
                        raw, value = observed_ready
                        if may_mutate and value['phase'] == 'ready' and not row['go_attempted']:
                            go(remote,row,raw)
                        elif value['phase'] in ('running','preflight','complete'):
                            require(row['go_attempted'], 'External/unowned Go observed')
                    row['status'] = 'awaiting-supervisor-join' if row['actor_exited'] else 'observing'
            except TRANSPORT as error:
                row['observation_error'] = type(error).__name__
            time.sleep(POLL_INTERVAL)
        row['status'] = 'pending'
        raise BrowserPmPending('PM observation deadline; preserve actor, consumers, GPU and original operation')
    except BrowserPmError as error:
        row['failure'] = str(error)
        raise
    except Exception as error:
        row['failure'] = str(error)
        raise BrowserPmError(str(error)) from error
