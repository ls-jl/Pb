#!/usr/bin/env python3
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
"""One-context, artifact-bound native MV3 operator for an explicitly named pen.

Example (operator opt-in; --help and host tests never access a device):
  python3 chromium/tests/extension_headless_device_trial.py \
    --serial MEA2300009007113 --archive /absolute/current-diagnostic.amr \
    --receipt /absolute/package-receipt.json --output /absolute/new-report.json \
    --http-device-port 49231 --cdp-device-port 49232 --cdp-host-port 49233 \
    --http-transport native --ack-no-sandbox

Copies only verified runtime bytes and frozen fixtures to a fresh owned
/userdisk/secondary/chromium-extension-trial-<nonce>. Never installs/stops apps,
changes modules/planes, or reuses user Profile data. Default deadline is 120s,
followed by bounded identity-checked TERM/cleanup. An offline device after
mutation or a live owned process leaves cleanup pending, never a pass.
For the explicit UID experiment, inaccessible storage ancestors may require a
temporary bind of ONLY this fresh owned tree under /run. Parent permissions are
unchanged; non-lazy unmount must succeed after all consumers exit, before removal.

This bounded operator runs ONE persistent or explicit --guest context, two
challenge phases. Repeat invocations produce separate one-context receipts;
they do NOT satisfy extension_runtime_trial's simultaneous two-Profile or
four-context milestone. That matrix requires a separate owned launcher (at
most two browsers per pen), not a relaxed matrix oracle. No cloud/native UI,
worker eviction, static DNR/matrix, action popup/options, sandbox or whole-device acceptance.
Additional probes cover read-only tab/window routing, isolated scripting,
effective badge-state restoration and one temporary DNR session rule only.

Native HTTP (default) builds only the bounded extension_fixture_http.c test
helper with clang-18 and the ARM64 SDK, verifies its ABI after AMR admission,
and records its source/binary hashes. It needs no reverse, LAN, or host HTTP
listener. --http-transport reverse explicitly selects the older host fixture;
unsupported reverse is pending before mutation, never a LAN fallback.
Keep the operator alive through cleanup; host SIGKILL/power loss cannot run
finally. The native helper expires independently; browser cleanup is host-owned.
Hard TERM is not normal Guest teardown and may leave a random RAM Guest
directory. This operator never glob-deletes /dev/shm or claims normal Guest
cleanup. Run persistent first against the newly rebuilt qualified archive.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import secrets
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import tarfile
import threading
import time
import zipfile
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package_launch as launch
import extension_runtime_trial as runtime_trial
import extension_fixture_bridge as fixture_bridge
import extension_native_api_probe as native_api_probe
from native_session_readiness import scoped_identity, terminate_scoped_supervisor
from remote_shell import checked_shell

ROOT = Path(__file__).resolve().parents[2]
SERIALS = frozenset(('7G12000010905426', 'MEB0400008900794', 'MEA2300009007113', 'MFB0500010603813'))
REMOTE_PARENT = '/userdisk/secondary'
MIN_AVAILABLE_KIB = 192 * 1024
MAX_OWNED_KIB = 640 * 1024
MAX_RUNTIME_BYTES = 3 * 1024**3
MAX_LOG_BYTES = 256 * 1024 - 1
q = shlex.quote


class PendingDeviceError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def sanitize_log(raw, http_port, ledger):
    """Only exact owned fixture URLs survive, without queries or fragments."""
    require(len(raw) <= MAX_LOG_BYTES, 'Browser log capture exceeded bound')
    allowed = {'about:blank'}
    if ledger:
        origin = 'http://127.0.0.1:' + str(http_port)
        allowed.add(origin + runtime_trial.PREFIX + 'page.js')
        for nonce in ledger.phases:
            for route in ('page', 'challenge', 'proof'):
                allowed.add(origin + runtime_trial.PREFIX + route + '/' + nonce)
        for name in ('background.js', 'content.js'):
            allowed.add('chrome-extension://' + ledger.extension_id + '/' + name)

    def redact(match):
        value = match.group()
        try:
            parsed = urlsplit(value)
            clean = parsed._replace(query='', fragment='').geturl()
            return clean if clean in allowed else '[redacted-url]'
        except ValueError:
            return '[redacted-url]'

    text = re.sub(r"\b(?:[a-zA-Z][a-zA-Z0-9+.-]*://|about:)[^\s<>\"']+", redact,
                  raw.decode('utf-8', errors='replace'))
    text = re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', '', text)
    text = text.encode()[:MAX_LOG_BYTES].decode('utf-8', errors='ignore')
    return dict(text=text, captured_bytes=len(raw), capture_limit_bytes=MAX_LOG_BYTES,
                raw_sha256=hashlib.sha256(raw).hexdigest(), sanitized=True,
                at_limit=len(raw) == MAX_LOG_BYTES)


def capture_browser_log(device, http_port, ledger):
    path = q(device.remote + '/browser.log')
    encoded = device.sh(device.owned_root() + ' || exit 75\n'
        f'test -f {path} && test ! -L {path} || exit 78\nhead -c {MAX_LOG_BYTES} {path} | base64',
        cleanup=True)
    raw = base64.b64decode(''.join(encoded.split()), validate=True)
    return sanitize_log(raw, http_port, ledger)


def relative(name):
    require(isinstance(name, str) and name and '\\' not in name and
            not any(ord(char) < 32 or ord(char) == 127 for char in name), 'Unsafe payload name')
    path = PurePosixPath(name)
    require(not path.is_absolute() and '..' not in path.parts and
            path.as_posix() == name and name != '.', 'Unsafe payload path')
    return path


def is_aarch64_elf(raw):
    return (len(raw) >= 64 and raw[:6] == b'\x7fELF\x02\x01' and
            int.from_bytes(raw[16:18], 'little') in (2, 3) and
            int.from_bytes(raw[18:20], 'little') == 183)


def admit(archive, receipt_path, destination, timeout):
    """Host-only admission, before constructing/calling any ADB transport."""
    destination = Path(destination)
    frozen = destination / 'qualified.amr'
    shutil.copyfile(archive, frozen)
    receipt_bytes = Path(receipt_path).read_bytes()
    receipt = runtime_trial.strict_json(receipt_bytes.decode())
    contract = launch.verify_launch_archive(frozen, receipt)
    with zipfile.ZipFile(frozen) as package:
        manifest = runtime_trial.strict_json(package.read('manifest.json').decode())
        props = manifest['props']
        require(receipt.get('diagnostics') is True and props.get('browser_diagnostics') is True,
                'A current qualified diagnostic AMR is required; never retrofit admission')
        bound = receipt.get('diagnostic_timeout_seconds')
        require(type(bound) is int and timeout <= bound <= 600 and
                props.get('browser_diagnostic_timeout_seconds') == bound,
                'Diagnostic timeout intent does not cover this trial')
        raw_manifest = package.read(launch.RUNTIME_MANIFEST_PATH)
        inventory = runtime_trial.strict_json(raw_manifest.decode())
        require(inventory['engine'] == 'pen_browser', 'Independent pen_browser required')
        rows = inventory['files']
        require(0 < len(rows) <= 8192 and
                sum(row['bytes'] for row in rows) <= MAX_RUNTIME_BYTES, 'Runtime extraction limit')
        with package.open('assets/browser-runtime/pen_browser') as source:
            engine = source.read(64)
        require(is_aarch64_elf(engine), 'Archived engine is not an AArch64 ELF')
        stage = destination / 'payload'
        runtime = stage / 'runtime'
        runtime.mkdir(parents=True)
        hashes = {}
        for row in rows:
            name = str(relative(row['path']))
            info = package.getinfo('assets/browser-runtime/' + name)
            mode = info.external_attr >> 16
            require(stat.S_ISREG(mode), 'Runtime entries must be regular files, not links')
            require(name != 'runtime-manifest.json', 'Runtime manifest cannot inventory itself')
            if name == 'pen_browser':
                require(mode & 0o111, 'Qualified engine is not executable')
            target = runtime / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with package.open(info) as source, target.open('xb') as output:
                shutil.copyfileobj(source, output)
            require(target.stat().st_size == row['bytes'] and digest(target) == row['sha256'],
                    'Extracted runtime changed: ' + name)
            target.chmod(stat.S_IMODE(mode) & 0o777)
            hashes['runtime/' + name] = row['sha256']
        (runtime / 'runtime-manifest.json').write_bytes(raw_manifest)
        hashes['runtime/runtime-manifest.json'] = hashlib.sha256(raw_manifest).hexdigest()
    before = runtime_trial.fingerprint()
    for source in runtime_trial.FIXTURES.rglob('*'):
        require(not source.is_symlink(), 'Fixture symlinks are forbidden')
        if source.is_file():
            name = source.relative_to(runtime_trial.FIXTURES)
            require('__pycache__' not in name.parts, 'Unexpected fixture cache')
            target = stage / 'fixtures' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            hashes['fixtures/' + name.as_posix()] = digest(target)
    require(before == runtime_trial.fingerprint(), 'Fixtures changed during admission')
    (stage / 'payload.sha256').write_text(''.join(
        value + '  ' + name + '\n' for name, value in sorted(hashes.items())))
    # Recheck current engine/artifact/source bindings after host extraction too.
    require(contract == launch.verify_launch_archive(frozen, receipt), 'Admission changed')
    return dict(stage=stage, archive=frozen, hashes=hashes,
                evidence=dict(archive_sha256=digest(frozen),
                    receipt_sha256=hashlib.sha256(receipt_bytes).hexdigest(),
                    launch_contract_sha256=receipt['launch_contract_sha256'],
                    runtime_manifest_sha256=contract['runtime_manifest_sha256'],
                    engine_sha256=hashes['runtime/pen_browser'],
                    source_inputs=contract['source_inputs'], fixture_inputs=before))


def mapping_rows(raw, serial=None):
    rows = []
    for line in raw.splitlines():
        fields = line.split()
        if not fields:
            continue
        require(len(fields) == 3 and all(0 < len(item) <= 256 and
                all(32 < ord(char) < 127 for char in item) for item in fields),
                'Unexpected ADB forwarding inventory')
        if serial is None or fields[0] == serial:
            rows.append(tuple(fields[1:]))
    require(len({row[0] for row in rows}) == len(rows), 'Duplicate ADB listeners')
    return rows


def sample_rows(raw, pgid, enforce_limits=True):
    groups = {int(pgid)} if isinstance(pgid, (str, int)) else {int(value) for value in pgid}
    require(groups and all(value > 1 for value in groups), 'Invalid owned process groups')
    rows = []
    browser_count = None
    for line in raw.splitlines():
        fields = line.split('|')
        if fields[0] == 'browsers' and len(fields) == 2:
            require(browser_count is None and fields[1].isdigit(), 'Invalid browser census')
            browser_count = int(fields[1])
            continue
        require(len(fields) == 6 and fields[0] == 'owned' and
                all(value.isdigit() for value in fields[1:]), 'Invalid owned memory census')
        pid, birth, group, pss, swap = map(int, fields[1:])
        require(pid > 1 and birth > 0 and group in groups, 'Unscoped owned process')
        rows.append(dict(pid=pid, birth=birth, pgid=group, pss_kib=pss, swap_pss_kib=swap))
    require(browser_count is not None, 'Missing global browser census')
    require(len(rows) <= 128 and len({row['pid'] for row in rows}) == len(rows), 'Invalid process count')
    if enforce_limits:
        require(browser_count <= 2, 'More than two browsers on this pen')
        require(sum(row['pss_kib'] + row['swap_pss_kib'] for row in rows) <= MAX_OWNED_KIB,
                'Owned PSS + SwapPSS exceeds 640 MiB')
    return rows


def launch_command(remote, nonce, cdp_port, guest, process_uid=None):
    require(re.fullmatch(r'[0-9a-f]{32}', nonce) and remote in (
        REMOTE_PARENT + '/chromium-extension-trial-' + nonce,
        '/run/pen-extension-trial-'+nonce+'/payload'), 'Invalid owned root')
    engine = remote + '/runtime/pen_browser'
    args = [engine, '--ozone-platform=headless', '--disable-gpu', '--no-sandbox',
            '--pen-diagnostics', '--remote-debugging-port=' + str(cdp_port),
            '--user-data-dir=' + remote + '/work/profile', '--pen-workdir=' + remote + '/work',
            '--pen-session=' + nonce, '--load-extension=' + remote + '/fixtures/mv3-runtime',
            '--disable-dev-shm-usage', '--no-first-run', 'about:blank']
    if guest:
        args.insert(-1, '--guest')
    identity_setup=''
    if process_uid is not None:
        require(type(process_uid) is int and 50000 <= process_uid < 60000, 'Invalid process identity')
        args[1:1]=['--pen-runtime','--pen-process-uid='+str(process_uid)]
        identity_setup=(f'chown -R {process_uid}:{process_uid} work tmp\n'
                        'chmod 711 .\nchmod -R a+rX runtime fixtures\n')
    script = f'''set -eu
ulimit -c 0
cd {q(remote)}
test "$(cat .owner)" = {q(nonce)}
pid=$$; birth=$(awk '{{print $22}}' /proc/$$/stat); group=$(awk '{{print $5}}' /proc/$$/stat)
test "$pid" = "$group"
umask 077
printf 'version=1\npid=%s\npgid=%s\nstarttime=%s\nruntime=%s\nworkdir=%s\n' \
 "$pid" "$group" "$birth" {q(remote + '/runtime')} {q(remote + '/work')} > identity.pending
mv identity.pending identity
{identity_setup}exec env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME={q(remote + '/work')} \
 LD_LIBRARY_PATH={q(remote + '/runtime/lib')} FONTCONFIG_FILE={q(remote + '/runtime/fonts.conf')} \
 FONTCONFIG_PATH={q(remote + '/runtime')} TMPDIR={q(remote + '/tmp')} \
 XDG_RUNTIME_DIR={q(remote + '/tmp')} {shlex.join(args)}'''
    return ('setsid sh -c ' + q(script) + ' </dev/null >' + q(remote + '/browser.log') + ' 2>&1 &\n'
            'i=0; while [ ! -f ' + q(remote + '/identity') + ' ]; do '
            'i=$((i+1)); [ "$i" -lt 50 ] || exit 73; sleep .1; done\ncat ' + q(remote + '/identity'))


def inspect_process_identity(raw, uid):
    fields={}
    for line in raw.splitlines():
        key,separator,value=line.partition(':')
        if key in ('Uid','Gid','Groups','CapInh','CapPrm','CapEff','CapBnd','CapAmb','NoNewPrivs'):
            require(separator and key not in fields, 'Ambiguous process security status')
            fields[key]=value.split()
    require(set(fields)=={'Uid','Gid','Groups','CapInh','CapPrm','CapEff','CapBnd','CapAmb','NoNewPrivs'},
            'Incomplete process security status')
    require(fields['Uid']==[str(uid)]*4 and fields['Gid']==[str(uid)]*4 and not fields['Groups'],
            'Process retained privileged credentials')
    require(fields['NoNewPrivs']==['1'] and all(len(fields[name])==1 and
        int(fields[name][0],16)==0 for name in ('CapInh','CapPrm','CapEff','CapBnd','CapAmb')),
        'Process retained capabilities or can gain privileges')
    return dict(uid=uid,gid=uid,supplementary_groups=[],capabilities='empty',no_new_privileges=True)


def pack_transport(stage, target):
    with tarfile.open(target,'w:gz',compresslevel=1) as archive:
        for path in sorted(stage.rglob('*')):
            require(not path.is_symlink(),'Transport cannot include a symlink')
            name=str(relative(path.relative_to(stage).as_posix()))
            info=archive.gettarinfo(str(path),arcname=name)
            info.uid=info.gid=0;info.uname=info.gname=''
            require(info.isfile() or info.isdir(),'Transport cannot include a special file')
            if info.isfile():
                with path.open('rb') as stream:archive.addfile(info,stream)
            else:archive.addfile(info)
    return dict(kind='gzip-tar',bytes=target.stat().st_size,sha256=digest(target))


def unpack_transport_command(device, transport_hash):
    require(re.fullmatch(r'[a-f0-9]{64}',transport_hash),'Invalid transport digest')
    # Firmware BusyBox tar need not include its optional gzip (-z) support.
    # Separate finite commands also expose inflate failures without pipefail.
    return ('set -eu\n'+device.owned_root()+' || exit 75\ncd '+q(device.remote)+'\n'
            'test "$(sha256sum payload.tar.gz | cut -d\' \' -f1)" = '+q(transport_hash)+'\n'
            'gzip -dc payload.tar.gz > payload.tar\ntar -xf payload.tar\n'
            'sha256sum -c payload.sha256 >/dev/null\nrm payload.tar payload.tar.gz')


class Device:
    def __init__(self, serial, remote, nonce, deadline):
        require(serial in SERIALS, 'Unknown pen serial')
        require(re.fullmatch(r'[0-9a-f]{32}', nonce) and
                remote == REMOTE_PARENT + '/chromium-extension-trial-' + nonce, 'Invalid owned root')
        self.serial, self.remote, self.nonce, self.deadline = serial, remote, nonce, deadline
        self.storage=remote
        self.mount_directory='/run/pen-extension-trial-'+nonce
        self.mount_attempted=False
        self.boot = None
        self.owner = None
        self.fixture_owner = None
        self.fixture_launch_attempted = False
        self.created = self.launch_attempted = False
        self.forward_attempted = self.reverse_attempted = False
        self.forward_owned = self.reverse_owned = False
        self.lock = threading.RLock()

    def adb(self, *args, cleanup=False, budget=None):
        require(budget is None or type(budget) is int and 1<=budget<=180,'Invalid ADB operation budget')
        cap=budget if budget is not None else 180 if args and args[0]=='push' else 8
        timeout = 8 if cleanup else min(cap,
                                        self.deadline - time.monotonic())
        require(timeout > 0, 'Trial deadline reached')
        with self.lock:
            return subprocess.check_output(['adb', '-s', self.serial, *map(str, args)],
                stdin=subprocess.DEVNULL, text=True, errors='strict', timeout=timeout).replace('\r', '')

    def sh(self, command, cleanup=False, budget=None):
        if self.boot:
            command = 'test "$(cat /proc/sys/kernel/random/boot_id)" = ' + q(self.boot) + ' || exit 74\n' + command
        return checked_shell(command, lambda wrapped: self.adb('shell', wrapped, cleanup=cleanup,
            **({'budget':budget} if budget is not None else {}))).strip()

    def preflight(self, ports, payload_bytes, native_http=False):
        try:
            state = self.adb('get-state').strip()
        except (subprocess.SubprocessError, OSError) as error:
            raise PendingDeviceError('Explicit pen is unavailable; no alternate device is selected') from error
        if state != 'device':
            raise PendingDeviceError('Explicit pen is offline; no alternate device is selected')
        raw = self.sh('uname -m; cat /proc/sys/kernel/random/boot_id; '
            "awk '$1==\"MemAvailable:\" {print $2}' /proc/meminfo")
        fields = raw.splitlines()
        require(len(fields) == 3 and fields[0] == 'aarch64' and
                re.fullmatch(r'[a-f0-9-]{36}', fields[1]) and fields[2].isdigit(), 'Pen identity unavailable')
        require(int(fields[2]) >= MIN_AVAILABLE_KIB, 'MemAvailable below 192 MiB')
        self.boot = fields[1]
        self.sh('set -eu\ntest -d /userdisk/secondary && test ! -L /userdisk && test ! -L /userdisk/secondary\n'
                'command -v setsid; command -v sha256sum; command -v awk; command -v readlink; '
                'command -v wc; command -v head; command -v base64; command -v gzip; command -v tar')
        available = self.sh("df -Pk /userdisk/secondary | tail -n 1 | awk '{print $4}'")
        require(available.isdigit() and int(available) * 1024 >= 3 * payload_bytes + 64 * 1024**2,
                'Insufficient candidate disk space')
        require(not any(row[0] == 'tcp:' + str(ports['host']) for row in
                mapping_rows(self.adb('forward', '--list'))), 'Host forward port is occupied')
        if not native_http:
            try:
                reverse = self.adb('reverse', '--list')
            except (subprocess.SubprocessError, OSError) as error:
                raise PendingDeviceError('Pen adbd reverse unsupported/unavailable; no mutation performed. '
                    'Select --http-transport native explicitly; no LAN fallback.') from error
            require(not any(row[0] == 'tcp:' + str(ports['http']) for row in
                    mapping_rows(reverse)), 'Device reverse port is occupied')
        sockets = self.sh(socket_inventory_command())
        listening_ports = {int(row.split()[1].rsplit(':', 1)[1], 16)
            for row in sockets.splitlines() if len(row.split()) >= 10 and row.split()[3] == '0A'}
        require(not listening_ports.intersection((ports['http'], ports['device'])), 'Device port is listening')
        require(int(self.sh(browser_count_command())) < 2, 'Two browsers already running on pen')
        return dict(architecture=fields[0], boot_id=self.boot, mem_available_kib=int(fields[2]))

    def owned_storage(self):
        return (f'test ! -L /userdisk && test ! -L /userdisk/secondary && '
                f'test -d {q(self.storage)} && test ! -L {q(self.storage)} && '
                f'test "$(cat {q(self.storage + "/.owner")})" = {q(self.nonce)}')

    def owned_root(self):
        check=self.owned_storage()
        if self.remote!=self.storage:
            check+=(f' && test ! -L {q(self.mount_directory)} && test ! -L {q(self.remote)}'
                    f' && test "$(cat {q(self.mount_directory+"/.owner")})" = {q(self.nonce)}'
                    f' && test {q(self.remote)} -ef {q(self.storage)}')
        return check

    def expose_for_uid(self):
        modes=self.sh('stat -c %a /userdisk /userdisk/secondary').splitlines()
        require(len(modes)==2 and all(re.fullmatch('[0-7]{3,4}',mode) for mode in modes),
                'Storage ancestor permissions unavailable')
        if all(int(mode,8)&1 for mode in modes):return dict(kind='direct',ancestor_modes=modes)
        self.sh('set -eu\ncommand -v mount; command -v umount; command -v mountpoint\n'
                'test -d /run && test ! -L /run')
        parent=self.mount_directory;alias=parent+'/payload'
        self.mount_attempted=True
        self.sh('set -eu\n'+self.owned_storage()+' || exit 75\numask 077\nmkdir '+q(parent)+'\n'
                'printf %s '+q(self.nonce)+' > '+q(parent+'/.owner')+'\nmkdir '+q(alias)+'\n'
                'chmod 711 '+q(parent)+'\nmount --bind '+q(self.storage)+' '+q(alias)+'\n'
                'mountpoint -q '+q(alias)+'\ntest '+q(alias)+' -ef '+q(self.storage),budget=20)
        self.remote=alias
        return dict(kind='owned-session-bind',ancestor_modes=modes,storage=self.storage,
                    accessible_root=alias,changes_parent_permissions=False)

    def release_exposure(self):
        if not self.mount_attempted:return
        parent=self.mount_directory;alias=parent+'/payload'
        # Also handle lost mount ACKs. A foreign/missing marker remains pending;
        # never use lazy unmount or delete through a still-mounted target.
        self.sh('set -eu\n'+self.owned_storage()+' || exit 75\nif [ -e '+q(parent)+' ]; then\n'
            'test ! -L '+q(parent)+' && test "$(cat '+q(parent+'/.owner')+')" = '+q(self.nonce)+'\n'
            'if [ -e '+q(alias)+' ] || [ -L '+q(alias)+' ]; then\n'
            ' test -d '+q(alias)+' && test ! -L '+q(alias)+'\n'
            ' if mountpoint -q '+q(alias)+'; then\n'
            '  test '+q(alias)+' -ef '+q(self.storage)+'\n  umount '+q(alias)+'\n fi\n'
            ' ! mountpoint -q '+q(alias)+'\n rmdir '+q(alias)+'\nfi\nrm '+q(parent+'/.owner')+'\n'
            'rmdir '+q(parent)+'\nfi',cleanup=True)
        self.remote=self.storage;self.mount_attempted=False

    def sample(self, cleanup=False, fixture=False):
        owner = self.fixture_owner if fixture else self.owner
        require(owner is not None, 'Unresolved process identity')
        owners = [(value, self.remote + suffix) for value, suffix in (
            (self.owner, '/runtime/pen_browser'), (self.fixture_owner, '/extension-fixture-http')) if value]
        selectors = '\n'.join(' ' + q(executable) + ') expected_group=' + q(value['pgid']) + ';;'
                              for value, executable in owners)
        command = (self.owned_root() + ' || exit 75\n' + process_census_functions() +
                   '\ncount=0\nfor p in /proc/[0-9]*; do\n' + r'''
 exe=$(readlink "$p/exe" 2>/dev/null) || continue
 stat_path=''
 pen_count_browser || exit 76
 case "$exe" in
''' + selectors + r'''
 *) continue;;
 esac
 if [ "$stat_path" != "$p/stat" ]; then
  pen_read_stat "$p/stat" || { [ ! -d "$p" ] && continue; exit 76; }
 fi
 [ "$group" = "$expected_group" ] || exit 76
 owned_birth=$birth; owned_group=$group
 file="$p/smaps_rollup"; [ -r "$file" ] || file="$p/smaps"
 memory=$(awk '$1=="Pss:" {p+=$2; a=1} $1=="SwapPss:" {s+=$2; b=1} END {if(!a || !b) exit 76; printf "%d|%d",p,s}' "$file" 2>/dev/null) || {
  [ ! -d "$p" ] && continue
  if pen_read_stat "$p/stat" && [ "$birth" != "$owned_birth" ]; then continue; fi
  exit 76
 }
 pen_read_stat "$p/stat" || { [ ! -d "$p" ] && continue; exit 76; }
 [ "$birth" = "$owned_birth" ] || continue
 [ "$group" = "$owned_group" ] || exit 76
 current_exe=$(readlink "$p/exe" 2>/dev/null) || { [ ! -d "$p" ] && continue; exit 76; }
 [ "$current_exe" = "$exe" ] || exit 76
 printf 'owned|%s|%s|%s|%s\n' "${p##*/}" "$birth" "$group" "$memory"
done
printf 'browsers|%s\n' "$count"''')
        rows = sample_rows(self.sh(command, cleanup=cleanup), [value['pgid'] for value, _ in owners], not cleanup)
        for value, _ in owners:
            require(all(str(row['birth']) == value['starttime'] for row in rows
                        if str(row['pid']) == value['pid']), 'Owned leader PID was reused')
        return [row for row in rows if not fixture or str(row['pgid']) == owner['pgid']]

    def terminate(self):
        require(self.owner is not None, 'Launch identity unresolved; candidate retained')
        pid, birth = self.owner['pid'], self.owner['starttime']
        current = self.sh(f'if [ -r /proc/{pid}/stat ]; then awk \'{{print $22}}\' /proc/{pid}/stat; '
                          f'readlink /proc/{pid}/exe; fi', cleanup=True).splitlines()
        if current and current[0] == birth:
            require(len(current) == 2 and current[1] == self.remote + '/runtime/pen_browser',
                    'Leader executable changed; refuse signal')
        terminate_scoped_supervisor(lambda command: self.sh(command, cleanup=True), self.owner,
                                    self.remote + '/runtime', self.remote + '/work')
        rows = [row for row in self.sample(cleanup=True) if row['pgid'] == int(self.owner['pgid'])]
        commands = []
        for row in rows:
            pid, birth = row['pid'], row['birth']
            commands.append(f'if [ "$(awk \'{{print $22}}\' /proc/{pid}/stat 2>/dev/null)" = {q(str(birth))} ] && '
                f'[ "$(readlink /proc/{pid}/exe 2>/dev/null)" = {q(self.remote + "/runtime/pen_browser")} ]; '
                f'then kill -TERM {pid} 2>/dev/null || test ! -d /proc/{pid}; fi')
        if commands:
            self.sh('\n'.join(commands), cleanup=True)

    def start_fixture(self, port, extension_id):
        remaining = int(self.deadline - time.monotonic())
        require(1 <= remaining <= 120, 'No time for native fixture')
        executable = self.remote + '/extension-fixture-http'
        identity = self.remote + '/fixture.identity'
        script = f'''set -eu
ulimit -c 0
cd {q(self.remote)}
{self.owned_root()} || exit 75
pid=$$; birth=$(awk '{{print $22}}' /proc/$$/stat); group=$(awk '{{print $5}}' /proc/$$/stat)
test "$pid" = "$group"
umask 077
printf 'version=1\npid=%s\npgid=%s\nstarttime=%s\nruntime=%s\nworkdir=%s\n' \
 "$pid" "$group" "$birth" {q(self.remote)} {q(self.remote + '/bridge')} > fixture.identity.pending
mv fixture.identity.pending fixture.identity
exec env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin {q(executable)} {q(self.remote)} {port} {q(extension_id)} {remaining}'''
        self.fixture_launch_attempted = True
        payload = self.sh('setsid sh -c ' + q(script) + ' </dev/null >' +
            q(self.remote + '/fixture.log') + ' 2>&1 &\n'
            'i=0; while [ ! -f ' + q(identity) + ' ]; do i=$((i+1)); '
            '[ "$i" -lt 50 ] || exit 73; sleep .1; done\ncat ' + q(identity))
        self.fixture_owner = scoped_identity(payload, self.remote, self.remote + '/bridge')
        require(self.fixture_owner is not None, 'Native fixture identity unavailable')
        runtime_trial.wait_for('Native fixture did not exec', lambda: bool(self.sample(fixture=True)), 5)
        expected = 'READY ' + self.fixture_owner['pid'] + ' ' + str(port)
        runtime_trial.wait_for('Native loopback helper readiness receipt missing',
            lambda: self.sh('cat ' + q(self.remote + '/fixture.log')) == expected, 3)

    def stop_fixture(self):
        if self.fixture_owner is None:
            payload = self.sh('cat ' + q(self.remote + '/fixture.identity'), cleanup=True)
            self.fixture_owner = scoped_identity(payload, self.remote, self.remote + '/bridge')
        require(self.fixture_owner is not None, 'Native fixture identity unresolved')
        pid, birth = self.fixture_owner['pid'], self.fixture_owner['starttime']
        current = self.sh(f'if [ -r /proc/{pid}/stat ]; then awk \'{{print $22}}\' /proc/{pid}/stat; '
            f'readlink /proc/{pid}/exe; fi', cleanup=True).splitlines()
        if current and current[0] == birth:
            require(len(current) == 2 and current[1] == self.remote + '/extension-fixture-http',
                    'Native fixture executable changed; refuse signal')
        terminate_scoped_supervisor(lambda command: self.sh(command, cleanup=True), self.fixture_owner,
                                    self.remote, self.remote + '/bridge')
        until = time.monotonic() + 5
        while time.monotonic() < until:
            if not self.sample(cleanup=True, fixture=True):
                return
            time.sleep(.1)
        raise ValueError('Native fixture remains after TERM')

    def verify_cdp_owner(self, port):
        pid = self.owner['pid']
        raw = self.sh(socket_inventory_command())
        inodes = []
        for line in raw.splitlines():
            fields = line.split()
            if len(fields) >= 10 and fields[3] == '0A' and int(fields[1].rsplit(':', 1)[1], 16) == port:
                require(fields[1].rsplit(':', 1)[0] in ('0100007F', '00000000000000000000000001000000'),
                        'CDP listener is not loopback-only')
                inodes.append(fields[9])
        require(len(inodes) == 1, 'CDP listener missing or ambiguous')
        links = self.sh(f'for fd in /proc/{pid}/fd/*; do readlink "$fd" || true; done').splitlines()
        require('socket:[' + inodes[0] + ']' in links, 'CDP is not owned by the exact browser leader')


def process_census_functions():
    # A fork can inherit the browser cmdline before Chromium adds --type.
    # A PID stat's comm may contain spaces/parentheses: split after its LAST
    # closing parenthesis, not at whitespace field 4 of the whole record.
    return r'''pen_read_stat() {
 stat_path=$1
 IFS= read -r stat < "$stat_path" 2>/dev/null || return 1
 fields=${stat##*) }
 [ "$fields" != "$stat" ] || return 1
 set -- $fields
 [ "$#" -ge 20 ] || return 1
 parent=$2; group=$3
 shift 19
 birth=$1
 case "$parent:$group:$birth" in *[!0-9:]*|:*|*::*|*:) return 1;; esac
}
pen_count_browser() {
 [ "${exe##*/}" = pen_browser ] || return 0
 cmdline=$(tr '\000' '\n' < "$p/cmdline" 2>/dev/null) || {
  [ ! -d "$p" ] && return 0
  return 76
 }
 case "$cmdline" in --type=*|*'
--type='*) return 0;; esac
 pen_read_stat "$p/stat" || {
  [ ! -d "$p" ] && return 0
  return 76
 }
 if [ "$parent" -gt 1 ] && [ "$(readlink "/proc/$parent/exe" 2>/dev/null)" = "$exe" ]; then
  return 0
 fi
 count=$((count+1))
}'''


def browser_count_command():
    return process_census_functions() + r'''
count=0; for p in /proc/[0-9]*; do
 exe=$(readlink "$p/exe" 2>/dev/null) || continue
 pen_count_browser || exit 76
done
echo "$count"'''


def socket_inventory_command():
    # The stock pens can omit IPv6 entirely. An existing but unreadable table
    # remains an error; absence is not an occupied/unknown IPv6 listener.
    return 'cat /proc/net/tcp || exit 75\nif [ -e /proc/net/tcp6 ]; then cat /proc/net/tcp6 || exit 75; fi'


class Guard:
    def __init__(self, device):
        self.device = device
        self.stop = threading.Event()
        self.error = None
        self.maximum = 0
        self.thread = threading.Thread(target=self.run, daemon=True)

    def check(self):
        require(time.monotonic() < self.device.deadline, 'Trial deadline reached')
        require(self.error is None, 'Resource guard failed: ' + str(self.error))

    def run(self):
        while not self.stop.is_set():
            try:
                self.check()
                rows = self.device.sample()
                require(any(str(row['pid']) == self.device.owner['pid'] for row in rows), 'Owned browser exited')
                if self.device.fixture_owner:
                    require(any(str(row['pid']) == self.device.fixture_owner['pid'] for row in rows),
                            'Owned native fixture exited')
                self.maximum = max(self.maximum, sum(row['pss_kib'] + row['swap_pss_kib'] for row in rows))
            except Exception as error:
                self.error = str(error)
                try:
                    self.device.terminate()
                except Exception:
                    pass  # Main cleanup records failures and retains the candidate.
                return
            self.stop.wait(1)


def cleanup(device, ports, host_port, report):
    errors = []
    retired = not device.launch_attempted
    if device.launch_attempted:
        try:
            if device.owner is None:
                payload = device.sh('cat ' + q(device.remote + '/identity'), cleanup=True)
                device.owner = scoped_identity(payload, device.remote + '/runtime', device.remote + '/work')
            device.terminate()
            until = time.monotonic() + 8
            while time.monotonic() < until:
                if not any(row['pgid'] == int(device.owner['pgid']) for row in device.sample(cleanup=True)):
                    retired = True
                    break
                time.sleep(.2)
            require(retired, 'Owned processes remain after TERM; candidate retained')
        except Exception as error:
            errors.append('process cleanup: ' + str(error))
    if device.fixture_launch_attempted:
        try:
            device.stop_fixture()
        except Exception as error:
            retired = False
            errors.append('native fixture cleanup: ' + str(error))
    for attempted, owned, kind, source, target in (
        (device.forward_attempted, device.forward_owned, 'forward', ports['host'], ports['device']),
        (device.reverse_attempted, device.reverse_owned, 'reverse', ports['http'], host_port)):
        if not attempted:
            continue
        try:
            rows = mapping_rows(device.adb(kind, '--list', cleanup=True),
                                device.serial if kind == 'forward' else None)
            own = ('tcp:' + str(source), 'tcp:' + str(target))
            require(not any(row[0] == own[0] and row != own for row in rows),
                    'Mapping changed; refusing to remove another owner')
            if own in rows:
                require(owned, 'Mapping creation was not acknowledged; refusing ambiguous removal')
                device.adb(kind, '--remove', own[0], cleanup=True)
            require(own not in mapping_rows(device.adb(kind, '--list', cleanup=True),
                    device.serial if kind == 'forward' else None), 'Owned mapping remained')
        except Exception as error:
            errors.append(kind + ' cleanup: ' + str(error))
    removed = False
    if device.mount_attempted and retired:
        try:
            device.release_exposure()
        except Exception as error:
            retired=False
            errors.append('owned mount cleanup: '+str(error))
    if device.created and retired:
        try:
            device.sh(device.owned_root() + ' || exit 75\nrm -rf -- ' + q(device.remote), cleanup=True)
            removed = True
        except Exception as error:
            errors.append('candidate cleanup: ' + str(error))
    report.update(cleanup_complete=not errors, cleanup_errors=errors,
                  owned_processes_retired=retired, candidate_retained=device.created and not removed,
                  storage_exposure_released=not device.mount_attempted)
    return not errors


def probe_native_core_apis(connection, ledger):
    require(len(connection['workers']) == 1, 'Expected the observed native MV3 worker')
    worker = next(iter(connection['workers'].values()))
    key = json.dumps('pen-sync-probe:' + ledger.run)
    value = json.dumps(ledger.run)
    result = connection['cdp'].evaluate(worker, '''(async () => {
      const info = await chrome.management.getSelf();
      const all = await chrome.permissions.getAll();
      const storage = await chrome.permissions.contains({permissions:['storage']});
      const forbidden = await chrome.permissions.contains({origins:['https://not-granted.invalid/*']});
      let deniedWithoutGesture = false;
      try { await chrome.permissions.request({permissions:['alarms']}); }
      catch(error) { deniedWithoutGesture = /gesture/i.test(String(error)); }
      const key = KEY, marker = VALUE;
      const before = (await chrome.storage.sync.get(key))[key];
      await chrome.storage.sync.set({[key]: marker});
      const readback = (await chrome.storage.sync.get(key))[key];
      const separate = (await chrome.storage.local.get(key))[key] === undefined;
      await chrome.storage.sync.remove(key);
      const removed = (await chrome.storage.sync.get(key))[key] === undefined;
      return {id: info.id, version: info.version, enabled: info.enabled,
        installType: info.installType, permissions: all.permissions,
        storage, forbidden, deniedWithoutGesture,
        syncInitiallyEmpty: before === undefined, syncReadback: readback,
        separate, removed};
    })()'''.replace('KEY', key).replace('VALUE', value))
    require(isinstance(result, dict) and result.get('id') == ledger.extension_id and
            result.get('version') == '1.0.0' and result.get('enabled') is True and
            result.get('installType') == 'development', 'Native management metadata mismatch')
    require(isinstance(result.get('permissions'), list) and
            {'storage', 'tabs', 'scripting', 'declarativeNetRequest'} <= set(result['permissions']) and
            result.get('storage') is True and result.get('forbidden') is False and
            result.get('deniedWithoutGesture') is True, 'Native permission checks failed')
    require(result.get('syncInitiallyEmpty') is True and result.get('syncReadback') == ledger.run and
            result.get('separate') is True and result.get('removed') is True,
            'Native local-only sync namespace failed')
    return result


def operate(args, report, payload):
    setup_started=time.monotonic()
    nonce = secrets.token_hex(32 // 2)
    remote = REMOTE_PARENT + '/chromium-extension-trial-' + nonce
    ports = dict(http=args.http_device_port, device=args.cdp_device_port, host=args.cdp_host_port)
    device = Device(args.serial, remote, nonce, time.monotonic() + getattr(args,'setup_timeout',240))
    report.update(remote=remote, nonce=nonce, milestone='core_mv3_single_context',
                  cross_profile_isolation_accepted=False, four_contexts_accepted=False,
                  normal_guest_cleanup_accepted=False,
                  guest_ram_directory_may_remain_after_term=bool(args.guest))
    server = guard = cdp = thread = ledger = None
    host_port = None
    original_fixtures = runtime_trial.FIXTURES
    try:
        report['stage']='preflight'
        native_http = args.http_transport == 'native'
        report['http_transport'] = args.http_transport
        report['device'] = device.preflight(ports, sum(path.stat().st_size for path in payload['stage'].rglob('*') if path.is_file()), native_http)
        process_uid=getattr(args,'process_uid',None)
        if process_uid is not None:
            require(not device.sh("awk -F: '$3=="+str(process_uid)+" {print $1}' /etc/passwd"),
                    'Requested test UID belongs to a system account')
            require(not device.sh("awk -F: '$3=="+str(process_uid)+" {print $1}' /etc/group"),
                    'Requested test GID belongs to a system group')
            used=device.sh("awk '$1==\"Uid:\" {print $2}' /proc/[0-9]*/status 2>/dev/null || true").splitlines()
            require(used and str(process_uid) not in used,'Requested test UID is active or unobservable')
        runtime_trial.FIXTURES = payload['stage'] / 'fixtures'
        ledger = fixture_bridge.DeviceLedger(device) if native_http else runtime_trial.Ledger()
        if not native_http:
            server = runtime_trial.server_for(ledger, '127.0.0.1', 0)
            host_port = server.server_port
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
        # Record intent first: a lost RPC reply cannot prove mkdir did not run.
        device.created = True
        device.sh('umask 077\nmkdir ' + q(remote) + '\nprintf %s ' + q(nonce) + ' > ' + q(remote + '/.owner'))
        # Each copied leaf is inventory-hashed, including fixtures; no install API.
        report['stage']='transfer'
        transport=payload['stage'].parent/'payload.tar.gz'
        report['transport']=pack_transport(payload['stage'],transport)
        transport_hash=report['transport']['sha256']
        device.adb('push',transport,remote+'/payload.tar.gz')
        device.sh(unpack_transport_command(device,transport_hash),budget=120)
        device.sh('set -eu\n'+device.owned_root() + ' || exit 75\ncd ' + q(remote) + '\nsha256sum -c payload.sha256 >/dev/null\n'
                  'mkdir work tmp bridge\nchmod 700 work tmp bridge\n'
                  'test "$(uname -m)" = aarch64\n'
                  f'test "$(awk \'$1=="MemAvailable:" {{print $2}}\' /proc/meminfo)" -ge {MIN_AVAILABLE_KIB}\n'
                  'test "$(' + browser_count_command() + ')" -lt 2',budget=60)
        if process_uid is not None:
            report['storage_exposure']=device.expose_for_uid()
            remote=device.remote
            report.update(remote=remote,storage_root=device.storage)
        report['setup_seconds']=round(time.monotonic()-setup_started,3)
        # Renew once, before any owned browser/helper starts. Transfer time is
        # not an active runtime window; runtime and helper limits stay finite.
        device.deadline=time.monotonic()+args.timeout
        report['stage']='native-http-start'
        require(payload['evidence']['source_inputs'] == launch.current_source_inputs(), 'Sources changed before launch')
        if native_http:
            report['native_http_helper'] = dict(payload['helper'])
            device.sh('chmod 700 ' + q(remote + '/extension-fixture-http'))
            device.start_fixture(ports['http'], ledger.extension_id)
            report['native_http_helper']['owner'] = dict(device.fixture_owner)
        else:
            device.reverse_attempted = True
            device.adb('reverse', '--no-rebind', 'tcp:' + str(ports['http']), 'tcp:' + str(host_port))
            device.reverse_owned = True
        device.forward_attempted = True
        device.adb('forward', '--no-rebind', 'tcp:' + str(ports['host']), 'tcp:' + str(ports['device']))
        device.forward_owned = True
        device.sh(f'test "$(awk \'$1=="MemAvailable:" {{print $2}}\' /proc/meminfo)" -ge {MIN_AVAILABLE_KIB}\n'
                  'test "$(' + browser_count_command() + ')" -lt 2')
        require(payload['evidence']['source_inputs'] == launch.current_source_inputs(), 'Sources changed before engine launch')
        device.launch_attempted = True
        report['stage']='browser-launch'
        identity = device.sh(launch_command(remote, nonce, ports['device'], args.guest,process_uid))
        device.owner = scoped_identity(identity, remote + '/runtime', remote + '/work')
        require(device.owner is not None, 'Native process-birth identity unavailable')
        report['owner'] = dict(device.owner)
        runtime_trial.wait_for('No live owned engine observed during startup (exec failure or early exit)', lambda: any(str(row['pid']) == device.owner['pid']
                              for row in device.sample()), min(10, args.timeout / 4))
        guard = Guard(device)
        guard.thread.start()
        endpoint = 'http://127.0.0.1:' + str(ports['host'])
        runtime_trial.wait_for('CDP not listening', lambda: cdp_listening(device, ports['device']), 10)
        guard.check()
        cdp = runtime_trial.CDP(endpoint, 5)
        report['stage']='runtime-probes'
        if process_uid is not None:
            report['process_identity']=[]
            for row in device.sample():
                if device.fixture_owner and row['pid']==int(device.fixture_owner['pid']):continue
                security=inspect_process_identity(device.sh('cat /proc/'+str(int(row['pid']))+'/status'),process_uid)
                report['process_identity'].append(dict(pid=row['pid'],birth=row['birth'],**security))
            require(report['process_identity'],'No nonroot browser process observed')
        api_events = native_api_probe.EventSocket(cdp.socket)
        cdp.socket = api_events
        original_call = cdp.call

        def guarded_call(*positional, **keywords):
            guard.check()
            result = original_call(*positional, **keywords)
            guard.check()
            return result

        cdp.call = guarded_call
        pages = [row for row in cdp.call('Target.getTargets')['targetInfos']
                 if row['type'] == 'page' and row['url'] == 'about:blank']
        require(len(pages) == 1, 'Expected one fresh native disposable page')
        connection = dict(label='guest' if args.guest else 'persistent', guest=args.guest,
                          cdp=cdp, workers={}, target=pages[0], page_session=cdp.attach(pages[0]['targetId']),
                          api_events=api_events)
        cdp.call('Page.enable', session=connection['page_session'])
        marker = secrets.token_hex(16)
        report.update(extension_id=ledger.extension_id, browser_version=cdp.version, phases=[])
        for count in (1, 2):
            guard.check()
            try:
                report['phases'].append(runtime_trial.run_phase(connection, ledger,
                    'http://127.0.0.1:' + str(ports['http']), marker,
                    None if count == 1 else marker, count, min(15, args.timeout / 4)))
            except Exception:
                # Observe only this disposable page/worker after failure. Do
                # not repair its DOM, resend proof, or turn a timeout into pass.
                try:
                    report['failed_page_observation'] = runtime_trial.page_observation(
                        cdp, connection['page_session'])
                    report['failed_worker_observations'] = [cdp.evaluate(worker,
                        '({url:location.href,secure:isSecureContext,origin:location.origin})')
                        for worker in connection['workers'].values()]
                    report['failed_network_events'] = api_events.events[-32:]
                except Exception as error:
                    report['failure_observation_error'] = str(error)
                raise
        guard.check()
        report['native_core_apis'] = probe_native_core_apis(connection, ledger)
        guard.check()
        report['single_context_runtime_observed'] = True
        report['native_extended_apis'] = {}
        native_api_probe.probe_native_extended_apis(connection, ledger, device.deadline,
                                                   report['native_extended_apis'])
        guard.check()
        if process_uid is not None:
            report['process_identity_after_extensions']=[]
            for row in device.sample():
                if device.fixture_owner and row['pid']==int(device.fixture_owner['pid']):continue
                security=inspect_process_identity(device.sh('cat /proc/'+str(int(row['pid']))+'/status'),process_uid)
                report['process_identity_after_extensions'].append(dict(pid=row['pid'],birth=row['birth'],**security))
            require(report['process_identity_after_extensions'],'No browser process after extension execution')
    finally:
        if device.fixture_launch_attempted:
            try:
                report['native_http_log']=device.sh(device.owned_root()+' || exit 75\nhead -c 4096 '+
                    q(device.remote+'/fixture.log'),cleanup=True)
            except Exception as error:report['native_http_log_error']=str(error)
        if guard:
            guard.stop.set()
            guard.thread.join(timeout=20)
            report['maximum_owned_pss_plus_swap_pss_kib'] = guard.maximum
        close_errors = []
        if device.launch_attempted:
            try:
                report['browser_log'] = capture_browser_log(device, ports['http'], ledger)
            except Exception as error:
                report['browser_log_capture_error'] = str(error)
        if isinstance(ledger, fixture_bridge.DeviceLedger):
            report['native_http_phase_receipts'] = {}
            for nonce in ledger.targets:
                entry = dict(proof_host_validated=False)
                report['native_http_phase_receipts'][nonce] = entry
                try:
                    entry['receipts'] = ledger.capture(nonce, cleanup=True)
                    ledger.import_receipts(nonce, entry['receipts'])
                    entry['proof_host_validated'] = ledger.phases[nonce]['proof'] is not None
                except Exception as error:
                    entry['error'] = str(error)
                    close_errors.append('Native HTTP receipt capture/validation: ' + str(error))
        try:
            if cdp:
                try:
                    cdp.close()
                except Exception as error:
                    close_errors.append('CDP close: ' + str(error))
            if server:
                try:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=3)
                except Exception as error:
                    close_errors.append('HTTP close: ' + str(error))
        finally:
            runtime_trial.FIXTURES = original_fixtures
            if guard and guard.thread.is_alive():
                report.update(cleanup_complete=False, cleanup_errors=['Resource guard did not stop; candidate retained'],
                              candidate_retained=device.created, owned_processes_retired=False)
            elif device.created or device.launch_attempted or device.fixture_launch_attempted or device.forward_attempted or device.reverse_attempted:
                cleanup(device, ports, host_port, report)
            else:
                report.update(cleanup_complete=True, cleanup_errors=[], candidate_retained=False,
                              owned_processes_retired=True)
            if close_errors or (guard and guard.thread.is_alive()):
                report['cleanup_complete'] = False
                report.setdefault('cleanup_errors', []).extend(close_errors or ['Resource guard did not stop'])


def cdp_listening(device, port):
    try:
        device.verify_cdp_owner(port)
        return True
    except ValueError as error:
        if str(error) == 'CDP listener missing or ambiguous':
            return False
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--serial', required=True, choices=sorted(SERIALS))
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--http-device-port', type=int, required=True)
    parser.add_argument('--cdp-device-port', type=int, required=True)
    parser.add_argument('--cdp-host-port', type=int, required=True)
    parser.add_argument('--timeout', type=int, default=120)
    parser.add_argument('--setup-timeout',type=int,default=240,help='Bounded preparation/transfer budget before the active trial')
    parser.add_argument('--http-transport', choices=('native', 'reverse'), default='native')
    parser.add_argument('--guest', action='store_true')
    parser.add_argument('--process-uid',type=int,help='Explicit nonroot UID experiment; fresh owned test data only')
    parser.add_argument('--ack-no-sandbox', action='store_true')
    args = parser.parse_args(argv)
    require(args.ack_no_sandbox, 'Explicit development-only no-sandbox acknowledgment required')
    require(args.process_uid is None or 50000 <= args.process_uid < 60000,'Invalid process identity')
    require(20 <= args.timeout <= 120, 'Timeout must be 20..120 seconds')
    require(60 <= args.setup_timeout <= 600,'Preparation timeout must be 60..600 seconds')
    require(all(1024 <= port <= 65535 for port in
        (args.http_device_port, args.cdp_device_port, args.cdp_host_port)) and
        args.http_device_port != args.cdp_device_port, 'Invalid or overlapping device ports')
    require(args.archive.is_absolute() and args.receipt.is_absolute() and args.output.is_absolute() and
            not args.output.resolve().is_relative_to(ROOT), 'Use absolute artifacts and new external evidence path')
    require(not args.output.exists(), 'Evidence path already exists')
    report = dict(kind='native_headless_extension_trial_v1', status='failed',
        single_context_runtime_observed=False, cleanup_complete=False,
        operator_sha256=digest(Path(__file__)), serial=args.serial,
        fixture_bridge_sha256=digest(Path(fixture_bridge.__file__)),
        sandbox='disabled-development-only', limitations=__doc__.split('This bounded operator')[1])
    # Admission failure cannot construct Device or invoke any adb command.
    with tempfile.TemporaryDirectory(prefix='pen-headless-extension-') as scratch:
        payload = admit(args.archive, args.receipt, Path(scratch), args.timeout)
        if args.http_transport == 'native':
            payload['helper'] = fixture_bridge.build_helper(payload['stage'])
            binary = payload['stage'] / 'extension-fixture-http'
            require(is_aarch64_elf(binary.read_bytes()[:64]), 'Fixture helper is not an AArch64 ELF')
            payload['hashes']['extension-fixture-http'] = digest(binary)
            with (payload['stage'] / 'payload.sha256').open('a') as inventory:
                inventory.write(payload['hashes']['extension-fixture-http'] + '  extension-fixture-http\n')
        report['admission'] = payload['evidence']
        with args.output.open('x') as output:
            try:
                operate(args, report, payload)
                if report['single_context_runtime_observed'] and report['cleanup_complete']:
                    if report.get('native_extended_apis', {}).get('accepted') is True:
                        report['status'] = 'passed_single_context_only'
                    else:
                        report['status'] = 'pending_extended_apis'
            except PendingDeviceError as error:
                report.update(status='pending_device', error=str(error))
            except (Exception, KeyboardInterrupt) as error:
                report['error'] = type(error).__name__ + ': ' + str(error)
            if not report['cleanup_complete'] and report.get('cleanup_errors'):
                report['status'] = 'cleanup_pending'
            output.write(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps(dict(status=report['status'], cleanup_complete=report['cleanup_complete'],
                          evidence=str(args.output))))
    return 0 if report['status'] == 'passed_single_context_only' else 1


if __name__ == '__main__':
    raise SystemExit(main())
