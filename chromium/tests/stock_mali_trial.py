#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Explicit reversible stock-kernel Mali bind/teardown trial, not GPU acceptance.

Only Orange/Y02 are eligible. Never forces admission, replaces a kernel or
unloads a pre-existing module. Bind/probe-only mode leaves MiniApp untouched;
explicit browser mode owns the isolated test app and restores Home. Pending
kernel/child work retains dependencies; an observation timeout is not completion.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from gpu_module_trial import added_kernel_lines, job_launch_command, proc_birth, unexpected_taint
from remote_shell import checked_shell

SERIALS = {'MEB0400008900794': 'disabled', 'MEA2300009007113': 'enabled'}
MODULES = ('pen_gpu_power', 'pen_gpu_platform', 'bifrost_kbase')
DEVICE = '/sys/bus/platform/devices/ff320000.gpu'
MALI_USERSPACE_SHA = '123514cc2e91c52fdb3bf0ac544b0bd2ad2052d359e642ab2e88f5fda2415991'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_candidate(receipt, module, helper, stock):
    if (receipt.get('kind') != 'stock-target-reference-linked-mali' or
            receipt.get('outcome') != 'linked-stock-target-candidate' or
            receipt.get('crc_or_vermagic_rewritten') is not False or
            not all(receipt.get(k) is True for k in (
                'inputs_unchanged', 'original_kernel_unchanged', 'vendor_source_unchanged',
                'toolchain_unchanged', 'module_scaffold_matches',
                'all_native_functions_and_direct_relocations_match'))):
        raise ValueError('Requires the completed unmodified native stock-target link')
    if module['sha256'] != receipt.get('module', {}).get('sha256'):
        raise ValueError('Mali bytes differ from the linked receipt')
    if (module['metadata'].get('name') != 'bifrost_kbase' or
            module['metadata'].get('license') not in ('GPL', 'GPL v2') or
            module['metadata'].get('depends') != 'pen_gpu_power'):
        raise ValueError('Unexpected Mali identity/license/dependency')
    for key in ('module_bytes', 'name_offset', 'neutral_scaffold_sha256', 'relocations'):
        if module[key] != stock[key]:
            raise ValueError('Stock module descriptor mismatch: '+key)
    if module['metadata'].get('vermagic') != stock['metadata'].get('vermagic'):
        raise ValueError('Stock vermagic mismatch; never override it')
    helper_hashes = {v for p, v in receipt.get('inputs_sha256', {}).items()
                     if p.endswith('/pen_gpu_power.ko')}
    if helper_hashes != {helper['sha256']}:
        raise ValueError('Power helper differs from the driver-linked helper')


def can_remove(before, current, boot_matches, jobs):
    return (boot_matches and current is not None and
            current['note'] == before['note'] and current['inode'] == before['inode'] and
            current['state'] == 'live' and current['refs'] == 0 and
            all(job['state'] == 'done' for job in jobs))


def probe_payload(runtime):
    """Select a small verified probe/driver closure, not the whole engine."""
    manifest = json.loads((runtime/'runtime-manifest.json').read_text())
    license_record = manifest['mali_redistribution']
    if (license_record.get('grant') != 'conditional-redistribution' or
            license_record.get('source', {}).get('sha256') != MALI_USERSPACE_SHA):
        raise ValueError('Probe requires the pinned conditionally licensed driver')
    rows = manifest['files']
    files = {row['path']: row['sha256'] for row in rows}
    if len(files) != len(rows):
        raise ValueError('Ambiguous runtime file records')
    names = {'libexec/pen-gpu-probe', 'lib/libdrm.so.2', 'lib/libgcc_s.so.1'}
    names.update(license_record['files'])
    if 'gpu/mali/lib/libmali.so.1' not in names:
        raise ValueError('Missing Mali library')
    result = {}
    for name in sorted(names):
        path = Path(name)
        if path.is_absolute() or '..' in path.parts or not (runtime/path).resolve().is_relative_to(runtime.resolve()):
            raise ValueError('Runtime payload escapes its root')
        digest = files.get(name)
        if digest != sha(runtime/path) or (name in license_record['files'] and
                digest != license_record['files'][name]):
            raise ValueError('Probe payload hash mismatch: '+name)
        result[name] = (runtime/path, digest)
    if result['gpu/mali/lib/libmali.so.1'][1] != MALI_USERSPACE_SHA:
        raise ValueError('Changed Mali userspace bytes')
    return result


def browser_configuration(archive, fixtures, capture):
    import zipfile
    from miniapp_rotation_trial import verify_capture_tool, verify_launch_archive
    receipt = json.loads((archive.parent/'package-receipt.json').read_text())
    verify_launch_archive(archive,receipt)
    if (sha(archive) != receipt.get('archive_sha256') or receipt.get('appid') != '8001237796221269' or
            receipt.get('gpu_mode') != 'auto' or
            not all(receipt.get(k) is True for k in ('diagnostics', 'diagnostic_capture', 'touch_trial')) or
            receipt.get('diagnostic_timeout_seconds') != 600 or
            receipt.get('test_url') != 'http://127.0.0.1:49153/rotation-seat.html?gpu=1'):
        raise ValueError('Requires an isolated bounded four-direction GPU diagnostic package')
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        if len(names) != len(set(names)) or any(name.endswith('.ko') or
                any(old in name for old in ('wpe-runtime', 'WPEWebKit', 'libv4l-rkmpp')) for name in names):
            raise ValueError('Browser child must not own modules, WPE or disputed media plugins')
        raw = package.read('assets/browser-runtime/runtime-manifest.json')
        manifest = json.loads(raw)
        if (hashlib.sha256(raw).hexdigest() != receipt['runtime_manifest_sha256'] or
                manifest.get('gpu_kernel_policy') != 'existing-device-only' or
                manifest.get('engine') != 'pen_browser' or manifest.get('tile_raster_trial') or
                manifest.get('repaint_window_trial_ms')):
            raise ValueError('Browser runtime differs or contains another rendering experiment')
    verify_capture_tool(archive, receipt, capture)
    return dict(archive=archive, capture=capture, fixtures=fixtures, archive_sha256=sha(archive),
                capture_sha256=sha(capture), fixture_inputs={name: sha(fixtures/name)
                for name in ('rotation-seat.html', 'rotation-webgl.js')})


class Trial:
    def __init__(self, serial, output, artifacts, shell=None, payload=None, browser_config=None):
        if serial not in SERIALS:
            raise ValueError('Only the explicitly authorized Orange/Y02 targets are eligible')
        self.serial, self.output, self.artifacts = serial, output, artifacts
        self.token = secrets.token_hex(8)
        self.remote = '/tmp/pen-stock-mali-'+self.token
        self.loaded = {}
        self.payload = payload or {}
        self.browser_config, self.browser_process = browser_config, None
        self.probe_remote = '/userdisk/pen-stock-mali-probe-'+self.token
        self.report = dict(kind='bounded-stock-mali-trial-v1', serial=serial, trial=self.token,
                           remote=self.remote, status='preflight', jobs=[], modules={},
                           cleanup_errors=[], browser_gpu_accepted=False, browser_gpu_trial_accepted=False,
                           full_kernel_abi_accepted=False, cleanup_complete=False,
                           cleanup_scope='owned modules/files and explicitly sampled platform/host/rail state',
                           whole_device_state_restore_accepted=False,
                           host_owner=dict(pid=os.getpid(), birth=proc_birth(Path('/proc/self/stat').read_text())))
        self.shell = shell

    def save(self):
        temporary = self.output/'receipt.tmp'
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(self.report, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(self.output/'receipt.json')

    def sh(self, command):
        if self.shell:
            return self.shell(command)
        return checked_shell(command, lambda wrapped: subprocess.check_output(
            ['adb', '-s', self.serial, 'shell', wrapped], text=True, timeout=20))

    def identity(self, name):
        if name not in MODULES:
            raise ValueError('Unexpected module name')
        path = '/sys/module/'+name
        if self.sh('if test -d '+path+'; then echo yes; else echo no; fi').strip() == 'no':
            return None
        note = base64.b64decode(''.join(self.sh('base64 '+path+'/notes/.note.gnu.build-id').split()), validate=True)
        return dict(note=hashlib.sha256(note).hexdigest(),
                    inode=self.sh('stat -c %i '+path).strip(),
                    state=self.sh('cat '+path+'/initstate').strip(),
                    refs=int(self.sh('cat '+path+'/refcnt').strip()))

    def refresh(self, job):
        text = self.sh('if test -f '+job['stem']+'.done; then cat '+job['stem']+
                       '.done; else printf pending; fi').strip()
        if text == 'pending':
            return False
        if not re.fullmatch(r'[0-9]{1,3}', text) or int(text) > 255:
            raise RuntimeError('Malformed operation result')
        job.update(state='done', code=int(text), output=self.sh('cat '+job['stem']+'.log'))
        self.save()
        return True

    def operation(self, command, timeout=20):
        job = dict(stem=self.remote+'/job'+str(len(self.report['jobs'])),
                   command=command, state='submitting')
        self.report['jobs'].append(job)
        self.save()
        # Record the submitted intent before RPC; transport failure is ambiguous.
        self.sh(job_launch_command(command, job['stem']))
        pid, stat = self.sh('cat '+job['stem']+'.ready').split('\n', 1)
        if not pid.isdigit():
            raise RuntimeError('Invalid detached operation identity')
        job.update(pid=pid, birth=proc_birth(stat), state='running')
        self.save()
        deadline = time.monotonic()+timeout
        while time.monotonic() < deadline:
            if self.refresh(job):
                return job['code']
            time.sleep(.1)
        job['state'] = 'observation_timeout'
        self.save()
        raise RuntimeError('Kernel call still unresolved; retain it and do not race module removal')

    def snapshot(self):
        processes = {}
        for pid in self.sh('pidof miniapp').split():
            if not pid.isdigit():
                raise RuntimeError('Invalid MiniApp PID')
            processes[pid] = proc_birth(self.sh('cat /proc/'+pid+'/stat'))
        return dict(boot=self.sh('cat /proc/sys/kernel/random/boot_id').strip(), miniapp=processes,
                    taint=int(self.sh('cat /proc/sys/kernel/tainted').strip()),
                    platform=self.sh('if test -d '+DEVICE+'; then stat -L -c %i '+DEVICE+'; fi').strip(),
                    override=self.sh('if test -r '+DEVICE+'/driver_override; then cat '+DEVICE+'/driver_override; fi').strip(),
                    binding=self.sh('if test -e '+DEVICE+'/driver; then readlink '+DEVICE+'/driver; fi').strip(),
                    dt=self.sh('base64 /sys/firmware/devicetree/base/gpu@ff320000/status').strip(),
                    rail=self.sh('for d in /sys/class/regulator/regulator.*; do '
                        'if test -r "$d/name" && test "$(cat "$d/name")" = vdd_cpu_npu_gpu; then '
                        'cat "$d/num_users"; cat "$d/microvolts"; fi; done'),
                    node=self.sh('if test -e /dev/mali0; then stat -c "%t:%T:%i" /dev/mali0; fi').strip())

    def preflight(self, abi, scaffold):
        if self.sh('uname -m; uname -r').splitlines() != ['aarch64', '5.10.160']:
            raise RuntimeError('Unsupported architecture/kernel')
        if self.sh('cat /proc/sys/kernel/modules_disabled').strip() != '0':
            raise RuntimeError('Module loading is disabled')
        self.sh('command -v nohup; command -v setsid; command -v insmod; command -v rmmod')
        resident = base64.b64decode(''.join(self.sh('base64 /sys/module/fake_keys/notes/.note.gnu.build-id').split()), validate=True)
        if hashlib.sha256(resident).hexdigest() != scaffold['build_note_sha256']:
            raise RuntimeError('Resident scaffold identity changed')
        for name in MODULES:
            if self.identity(name) is not None:
                raise RuntimeError('Pre-existing module is not owned: '+name)
        self.sh('test ! -d /sys/module/pen_gpu_probe && test ! -d /sys/module/pen_gpu_bootstrap')
        # Never log the full command line, which may contain identifiers/secrets.
        slots = re.findall(r'(?:^|\s)androidboot.slot_suffix=(_[ab])(?=\s|$)', self.sh('cat /proc/cmdline'))
        if len(slots) != 1:
            raise RuntimeError('Ambiguous active boot slot')
        boot = self.sh('sha256sum /dev/block/by-name/boot'+slots[0]).split()[0]
        if boot != abi['stock_boot_sha256'] or self.sh('cat /proc/version').strip() != abi['kernel_version']:
            raise RuntimeError('Live stock boot/version differs from layout witness')
        self.report['active_boot_sha256'] = boot
        before = self.snapshot()
        dt = base64.b64decode(''.join(before['dt'].split()), validate=True)
        enabled = SERIALS[self.serial] == 'enabled'
        if (before['binding'] or before['node'] or
                bool(before['platform']) != enabled or
                dt not in ((b'ok\0', b'okay\0') if enabled else (b'disabled\0',))):
            raise RuntimeError('Actual platform/DT/node does not match this SKU admission')
        self.report.update(before=before, kernel_log_before=self.sh('dmesg'))
        self.save()

    def load(self, name, options=''):
        path, metadata = self.artifacts[name]
        destination = self.remote+'/'+name+'.ko'
        subprocess.run(['adb', '-s', self.serial, 'push', str(path), destination],
                       check=True, text=True, capture_output=True, timeout=30)
        if self.sh('sha256sum '+destination).split()[0] != metadata['sha256']:
            raise RuntimeError('Transferred module hash mismatch')
        self.sh('chmod 600 '+destination)
        self.report.setdefault('intentions', {})[name] = dict(metadata=metadata, job=len(self.report['jobs']))
        self.save()
        code = self.operation('insmod '+shlex.quote(destination)+options)
        identity = self.identity(name)
        if code or not identity or identity['note'] != metadata['build_note_sha256'] or identity['state'] != 'live':
            raise RuntimeError('Normal load rejected/not ready: '+name)
        self.loaded[name] = identity
        self.report['modules'][name] = identity
        self.save()
        if unexpected_taint(self.report['before']['taint'], int(self.sh('cat /proc/sys/kernel/tainted').strip())):
            raise RuntimeError('Unexpected kernel taint during load')

    def exercise(self):
        if self.browser_config:
            return self.exercise_browser()
        if not self.payload:
            time.sleep(1)
            return
        root = self.probe_remote
        self.sh('test -x /bin/timeout; umask 077; mkdir -m 700 '+root+
                ' && printf %s '+self.token+' > '+root+'/owner')
        self.report.update(probe_directory_created=True, probe_remote=root,
                           probe_payload={name: digest for name, (_, digest) in self.payload.items()})
        self.save()
        for name, (source, digest) in self.payload.items():
            destination = root+'/'+name
            self.sh('mkdir -p -m 700 '+shlex.quote(str(Path(destination).parent)))
            subprocess.run(['adb', '-s', self.serial, 'push', str(source), destination],
                           check=True, capture_output=True, text=True, timeout=90)
            if self.sh('sha256sum '+shlex.quote(destination)).split()[0] != digest:
                raise RuntimeError('Transferred userspace payload changed')
            self.sh('chmod '+('700' if name == 'libexec/pen-gpu-probe' else '600')+' '+shlex.quote(destination))
        command = ('env -i PATH=/usr/bin:/bin LANG=C HOME='+root+' TMPDIR='+root+
                   ' LD_LIBRARY_PATH='+root+'/gpu/mali/lib:'+root+'/lib'+
                   ' LD_PRELOAD='+root+'/gpu/mali/lib/libpen-mali-gbm-compat.so'+
                   ' /bin/timeout -k 2s 20s '+root+'/libexec/pen-gpu-probe /dev/dri/card0')
        code = self.operation(command, timeout=30)
        job = self.report['jobs'][-1]
        self.report['userspace_probe'] = dict(code=code, output=job['output'])
        self.save()
        if code or 'gpu_probe: result=ok linear_dmabuf=1 cpu_map=1 scanout=1' not in job['output'] or not re.search(
                r'gl_vendor=ARM.*renderer=Mali', job['output']):
            raise RuntimeError('EGL/GLES/GBM component probe failed; not browser acceptance')
        self.sh('for p in /proc/[0-9]*/exe; do e=$(readlink "$p" 2>/dev/null); case "$e" in '+
                root+'/*) exit 1;; esac; done')
        self.report['userspace_component_passed'] = True
        self.save()

    def exercise_browser(self):
        config = self.browser_config
        profile = 'x7-landscape' if self.serial == 'MEB0400008900794' else 'y02'
        command = [sys.executable, '-u', '-B', str(Path(__file__).with_name('miniapp_rotation_trial.py')),
                   '--serial', self.serial, '--archive', str(config['archive']),
                   '--output', str(self.output/'browser'), '--device-profile', profile, '--gpu-actions',
                   '--stock-gpu-owner', str(self.output/'receipt.json'),
                   '--fixture-directory', str(config['fixtures']), '--capture-tool', str(config['capture'])]
        task = dict(state='starting', command=command, archive_sha256=config['archive_sha256'],
                    capture_sha256=config['capture_sha256'], fixture_inputs=config['fixture_inputs'],
                    sources={name: sha(Path(__file__).with_name(name)) for name in (
                        'miniapp_rotation_trial.py', 'stock_gpu_browser_guard.py',
                        'collect_gpu_scope.py', 'native_map_snapshot.py')})
        self.report['browser_task'] = task
        self.save()
        with (self.output/'browser.log').open('x') as log:
            self.browser_process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log,
                                                    stderr=subprocess.STDOUT, start_new_session=True)
            pid = self.browser_process.pid
            task.update(state='running', pid=pid, birth=proc_birth(Path('/proc/'+str(pid)+'/stat').read_text()))
            self.save()
            try:
                code = self.browser_process.wait(timeout=1200)
            except subprocess.TimeoutExpired:
                task['state'] = 'observation_timeout'
                self.save()
                raise RuntimeError('Browser child still live; retain module owners and poll the same child') from None
        task.update(state='done', code=code)
        self.save()
        if code:
            raise RuntimeError('Actual browser GPU trial failed; inspect browser.log and its receipt')
        result = json.loads((self.output/'browser/receipt.json').read_text())
        if (result.get('outcome') != 'verified-four-direction-native-gpu' or not result.get('restored') or
                not result.get('module_guard_verified') or len(result.get('modes', [])) != 4 or
                any(not row.get('gpu_evidence') for row in result['modes'])):
            raise RuntimeError('Browser child lacks actual four-direction GPU/cleanup evidence')
        if sha(config['archive']) != config['archive_sha256'] or sha(config['capture']) != config['capture_sha256'] or any(
                sha(config['fixtures']/name) != digest for name, digest in config['fixture_inputs'].items()) or any(
                sha(Path(__file__).with_name(name)) != digest for name, digest in task['sources'].items()):
            raise RuntimeError('Browser test inputs changed')
        self.report.update(browser_gpu_trial_accepted=True,
            browser_trial_scope='four-direction cooperative output, configured touch, WebGL progress and scoped Mali maps',
            browser_receipt_sha256=sha(self.output/'browser/receipt.json'))
        self.save()

    def remove_payload(self):
        if not self.report.get('probe_directory_created'):
            return
        root = self.probe_remote
        if self.sh('cat '+root+'/owner') != self.token:
            raise RuntimeError('Userspace payload ownership changed')
        self.sh('for p in /proc/[0-9]*/exe; do e=$(readlink "$p" 2>/dev/null); case "$e" in '+
                root+'/*) exit 1;; esac; done')
        directories = {parent for name in self.payload for parent in Path(name).parents if str(parent) != '.'}
        self.sh('rm -f '+root+'/owner '+' '.join(shlex.quote(root+'/'+name) for name in self.payload))
        for parent in sorted(directories, key=lambda p: len(p.parts), reverse=True):
            self.sh('rmdir '+shlex.quote(root+'/'+str(parent)))
        self.sh('rmdir '+root)
        self.report['probe_directory_removed'] = True

    def remove(self, name):
        current = self.identity(name)
        if current is None:
            raise RuntimeError('Owned module disappeared without a terminal removal')
        boot_matches = self.sh('cat /proc/sys/kernel/random/boot_id').strip() == self.report['before']['boot']
        if not can_remove(self.loaded[name], current, boot_matches, self.report['jobs']):
            raise RuntimeError('Module not unreferenced/live/owned or operation still pending: '+name)
        if name in ('bifrost_kbase', 'pen_gpu_platform'):
            if self.sh('stat -L -c %i '+DEVICE).strip() != self.report['platform_inode']:
                raise RuntimeError('Platform object identity changed')
            expected = 'pen-mali-'+self.token if name == 'bifrost_kbase' else 'pen-gpu-hold-'+self.token
            if self.sh('cat '+DEVICE+'/driver_override').strip() != expected:
                raise RuntimeError('Platform ownership override changed')
            if name == 'pen_gpu_platform':
                self.sh('test ! -e '+DEVICE+'/driver && test ! -e /dev/mali0')
        if self.operation('rmmod '+name) or self.identity(name) is not None:
            raise RuntimeError('Normal removal failed: '+name)
        del self.loaded[name]
        self.save()

    def cleanup(self):
        try:
            if self.browser_process is not None:
                if self.browser_process.poll() is None:
                    raise RuntimeError('Browser child remains live; no concurrent module removal')
                self.sh('test -z "$(pidof pen_browser weston browser-supervisor pen-vis-copy pen-alpha-reader)"')
            # Refresh the same operation, never infer completion from absent sysfs.
            for job in self.report['jobs']:
                if job['state'] != 'done':
                    self.refresh(job)
            for name, intent in self.report.get('intentions', {}).items():
                if name in self.loaded:
                    continue
                current = self.identity(name)
                if current is None:
                    continue
                job = self.report['jobs'][intent['job']]
                if (job['state'] == 'done' and job['code'] == 0 and
                        current['note'] == intent['metadata']['build_note_sha256']):
                    self.loaded[name] = current
                    self.report['modules'][name] = current
                else:
                    self.report.setdefault('unresolved_modules', []).append(name)
                    raise RuntimeError('Unresolved module admission: '+name)
            for name in reversed(MODULES):
                if name in self.loaded:
                    self.remove(name)
            if any(job['state'] != 'done' for job in self.report['jobs']):
                raise RuntimeError('Pending kernel call retained; no concurrent cleanup')
            after = self.snapshot()
            self.report.update(after=after, kernel_log_after=self.sh('dmesg'))
            before = self.report['before']
            for key in ('boot', 'miniapp', 'platform', 'override', 'binding', 'dt', 'node'):
                if before[key] != after[key]:
                    raise RuntimeError('State not restored: '+key)
            if before['rail'].splitlines()[:1] != after['rail'].splitlines()[:1]:
                raise RuntimeError('Shared rail consumer count not restored')
            added = added_kernel_lines(self.report['kernel_log_before'], self.report['kernel_log_after'])
            self.report['kernel_log_added'] = added
            if unexpected_taint(before['taint'], after['taint']) or any(re.search(
                    r'WARNING:|BUG:|Oops:|underflow|soft lockup|refcount_t:', line) for line in added):
                raise RuntimeError('New kernel fault/taint requires review')
            if self.report.get('directory_created'):
                if self.sh('cat '+self.remote+'/owner') != self.token:
                    raise RuntimeError('Temporary directory owner changed')
                names = ['owner']+[name+'.ko' for name in MODULES]
                names += ['job'+str(i)+suffix for i in range(len(self.report['jobs']))
                          for suffix in ('.log', '.done', '.tmp', '.ready', '.ready.tmp')]
                self.sh('rm -f '+' '.join(self.remote+'/'+name for name in names)+'; rmdir '+self.remote)
            self.remove_payload()
            self.report['cleanup_complete'] = True
        except BaseException as error:
            self.report['cleanup_errors'].append(str(error))
        # Preserve failure evidence even when safe removal was refused. A lost
        # transport is not a reason to issue another init/exit or clear owners.
        try:
            self.report['latest_boot'] = self.sh('cat /proc/sys/kernel/random/boot_id').strip()
            self.report['kernel_log_latest'] = self.sh('dmesg')
        except BaseException as error:
            self.report['cleanup_errors'].append('Latest evidence unavailable: '+str(error))
        self.report['owned_modules_remaining'] = sorted(self.loaded)
        self.save()

    def run(self, abi, scaffold):
        self.save()
        try:
            self.preflight(abi, scaffold)
            self.sh('umask 077; mkdir -m 700 '+self.remote+' && printf %s '+self.token+' > '+self.remote+'/owner')
            self.report['directory_created'] = True
            self.load('pen_gpu_power')
            option = 'admit_enabled=1' if SERIALS[self.serial] == 'enabled' else 'admit_disabled=1'
            self.load('pen_gpu_platform', ' '+option+' trial='+self.token)
            inode = self.sh('stat -L -c %i '+DEVICE).strip()
            self.report['platform_inode'] = inode
            self.sh('test ! -e '+DEVICE+'/driver && test ! -e /dev/mali0')
            if (self.sh('cat /sys/module/pen_gpu_platform/parameters/admission_status').strip() != '0' or
                    self.sh('cat /sys/module/pen_gpu_platform/parameters/trial').strip() != self.token or
                    self.sh('cat '+DEVICE+'/driver_override').strip() != 'pen-gpu-hold-'+self.token or
                    (SERIALS[self.serial] == 'enabled' and inode != self.report['before']['platform'])):
                raise RuntimeError('Platform admission did not retain the expected guard/object')
            self.save()
            self.load('bifrost_kbase', ' pen_platform_trial='+self.token)
            bound = self.snapshot()
            if (not bound['node'] or Path(bound['binding']).name != 'pen-mali-'+self.token or
                    bound['override'] != 'pen-mali-'+self.token or bound['platform'] != inode):
                raise RuntimeError('Driver did not bind the exact guarded GPU/create its node')
            self.report.update(status='bound', bound=bound, kernel_log_bound=self.sh('dmesg'))
            self.save()
            self.exercise()
        except BaseException as error:
            self.report.update(status='failed', error=str(error))
            self.save()
        finally:
            if 'before' in self.report:
                self.cleanup()
        if self.report['status'] == 'bound':
            self.report['status'] = 'bound-and-restored' if self.report['cleanup_complete'] else 'cleanup-failed'
        self.save()
        return self.report['status'] == 'bound-and-restored'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', choices=tuple(SERIALS), required=True)
    for name in ('mali', 'mali-receipt', 'helper', 'platform', 'helper-receipt',
                 'stock-module', 'kernel-exports', 'platform-abi', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--allow-reversible-driver-trial', action='store_true', required=True)
    parser.add_argument('--runtime', type=Path, help='Optional verified EGL/GLES/GBM component payload; not a browser test')
    for name in ('browser-archive', 'browser-fixtures', 'browser-capture-tool'):
        parser.add_argument('--'+name, type=Path)
    args = parser.parse_args()
    browser_options = (args.browser_archive, args.browser_fixtures, args.browser_capture_tool)
    if any(browser_options) and (not all(browser_options) or args.runtime):
        parser.error('Browser mode needs archive, fixtures and capture tool; keep it separate from --runtime probe')
    from inspect_gpu_module import inspect, verify
    from inspect_stock_platform_abi import validate_platform_abi
    from link_g17_stock_module import modinfo
    receipt = json.loads(args.mali_receipt.read_text())
    helper_receipt = json.loads(args.helper_receipt.read_text())
    exports = json.loads(args.kernel_exports.read_text())
    abi = json.loads(args.platform_abi.read_text())
    stock = inspect(args.stock_module)
    helper = verify(args.helper, args.stock_module, exports['exports'], 'helper')
    platform = verify(args.platform, args.stock_module, exports['exports'], 'platform')
    mali = inspect(args.mali)
    validate_candidate(receipt, mali, helper, stock)
    validate_platform_abi(platform, abi, exports)
    if platform['metadata'].get('version') != 'guarded-platform-4':
        raise ValueError('Requires the release-lease platform with borrowed DMA restoration')
    if (helper_receipt.get('outcome') != 'linked-helper-candidate' or not all(
            helper_receipt.get(k) is True for k in ('source_unchanged', 'controller_patches_unchanged', 'toolchain_unchanged'))):
        raise ValueError('Helper build incomplete or inputs changed')
    for name, metadata in (('pen_gpu_power.ko', helper), ('pen_gpu_platform.ko', platform)):
        if metadata['sha256'] != helper_receipt['modules'][name]['sha256']:
            raise ValueError('Helper/platform not paired by receipt')
    for path, digest in receipt['inputs_sha256'].items():
        if sha(path) != digest:
            raise ValueError('Linked input changed: '+path)
    namespaces = set(modinfo(args.mali).get('import_ns', []))
    for name in set(mali['imports'])-set(helper['exports']):
        record = exports['exports'].get(name)
        if record is None or record['namespace'] and record['namespace'] not in namespaces:
            raise ValueError('Missing target import/namespace: '+name)
    if set(mali['exports']) & set(exports['exports']):
        raise ValueError('Driver exports collide with actual kernel')
    payload = probe_payload(args.runtime) if args.runtime else None
    browser_config = browser_configuration(*browser_options) if all(browser_options) else None
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    artifacts = dict(pen_gpu_power=(args.helper, helper), pen_gpu_platform=(args.platform, platform),
                     bifrost_kbase=(args.mali, mali))
    trial = Trial(args.serial, args.output, artifacts, payload=payload, browser_config=browser_config)
    trial.report['actor_sha256'] = sha(__file__)
    trial.report['inputs'] = {name: dict(path=str(getattr(args, name)), sha256=sha(getattr(args, name)))
                             for name in ('mali', 'mali_receipt', 'helper', 'platform', 'helper_receipt',
                                          'stock_module', 'kernel_exports', 'platform_abi')}
    ok = trial.run(abi, stock)
    print(json.dumps({key: trial.report.get(key) for key in ('serial', 'trial', 'status', 'error',
          'cleanup_complete', 'cleanup_errors', 'owned_modules_remaining', 'browser_gpu_accepted',
          'browser_gpu_trial_accepted')}, indent=2))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
