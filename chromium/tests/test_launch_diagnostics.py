# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the production host worker on a socketpair against local TLS only."""
import gzip
import http.server
import json
import os
from pathlib import Path
import socket
import sqlite3
import ssl
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]


class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        cls.worker = root / 'worker'
        (root / 'main.cc').write_text(
            '#define PEN_LAUNCH_TEST\n#include "pen-launch-diag.cc"\n'
            'int outcome(char** a){puts(launch::gpuOwnerReason(a[2],a[3],1).c_str());return 0;}\n'
            'int trace(char** a){pen_gpu_trace t{};pen_gpu_trace_open(&t,a[2],a[3],1,PEN_GPU_SUPERVISOR);'
            'if(!t.meter)return 1;t.record.requested=PEN_GPU_MODE_AUTO;t.record.result=PEN_GPU_ACTIVE;'
            'pen_gpu_trace_event(&t,PEN_GPU_PROFILE,PEN_GPU_OK,0,0);'
            'pen_gpu_trace_event(&t,PEN_GPU_FIRST_FRAME,PEN_GPU_TIMEOUT,0,0);'
            'pen_gpu_trace_event(&t,PEN_GPU_RETRY_CPU,PEN_GPU_OK,PEN_GPU_EXIT,91);'
            'pen_gpu_trace_close(&t);return 0;}\n'
            'int witness(char** a){pen_gpu_trace t{};pen_gpu_trace_open(&t,a[2],a[3],1,PEN_GPU_SUPERVISOR);'
            'if(!t.meter)return 1;t.record.requested=PEN_GPU_MODE_AUTO;t.record.result=PEN_GPU_UNAVAILABLE;'
            'pen_gpu_trace_event(&t,PEN_GPU_PROFILE,PEN_GPU_OK,0,0);pen_gpu_trace_close(&t);'
            't={};pen_gpu_trace_open(&t,a[2],a[3],1,PEN_GPU_OWNER);if(!t.meter)return 1;'
            't.record.route=PEN_GPU_OWNED;t.record.boot_slot=1;t.record.boot_device=UINT64_MAX;'
            'memset(t.record.boot_sha256,\'d\',64);pen_gpu_trace_event(&t,PEN_GPU_BOOT_HASH,PEN_GPU_FAILED,0,0);'
            'pen_gpu_trace_close(&t);return 0;}\n'
            'int presented(char** a){pen_renderer_state f{};f.kind=PEN_RENDERER_CPU_UNAVAILABLE;'
            'f.flags=PEN_RENDERER_DISABLED|PEN_RENDERER_PRESENTED|PEN_RENDERER_REASON_UNAVAILABLE;'
            'f.generation=1;f.browser_pid=10;f.supervisor_pid=11;f.presentation_epoch=1;'
            'f.browser_birth=f.supervisor_birth=f.sequence=1;f.observed_us=launch::nowNS()/1000;'
            'memcpy(f.session,a[3],32);unsigned char b[PEN_RENDERER_WIRE_SIZE];'
            'if(!pen_renderer_encode(&f,b,sizeof(b)))return 1;'
            'int dir=open(a[2],O_RDONLY|O_DIRECTORY|O_CLOEXEC);'
            'return !launch::atomicText(dir,"browser-renderer",std::string((char*)b,sizeof(b)));}\n'
            'int main(int n,char** a){if(n==4 && !strcmp(a[1],"--outcome"))return outcome(a);'
            'if(n==2 && !strcmp(a[1],"--meter-size")){printf("%zu",sizeof(pen_launch_input));return 0;}'
            'if(n==3 && !strcmp(a[1],"--record"))return launch::record(a[2]);'
            'if(n==3 && !strcmp(a[1],"--clear-log"))return !pen::run_log::Journal(a[2]).Clear();'
            'if(n==3 && !strcmp(a[1],"--pause-log"))return !pen::run_log::Journal(a[2]).SetEnabled(false);'
            'if(n==4 && !strcmp(a[1],"--append-log")){pen::run_log::Journal j(a[2]);return !j.Append(a[3],true);}'
            'if(n==3 && !strcmp(a[1],"--audio-findings")){printf("%u\\n",launch::audioFindings(a[2]));return 0;}'
            'if(n==3 && !strcmp(a[1],"--fill-log")){pen::run_log::Journal j(a[2]);'
            'std::string padding;for(int i=0;i<140;++i)padding+=" count=12345678901234567890";'
            'for(int i=0;i<700;++i)if(!j.Append("Pen native supervisor: generation="+std::to_string(i)+padding))return 2;return !j.Sync();}'
            'if(n==7 && !strcmp(a[1],"--manual"))return launch::manual(a[2],a[3],a[4],a[5],a[6]);'
            'if(n==4 && !strcmp(a[1],"--trace"))return trace(a);'
            'if(n==4 && !strcmp(a[1],"--witness"))return witness(a);'
            'if(n==4 && !strcmp(a[1],"--presented"))return presented(a);'
            'if(n==3 && !strcmp(a[1],"--pcm")){launch::AudioReadback r;r.path=launch::playbackPath(a[2]);'
            'puts(launch::audioRoute(r).c_str());return 0;}'
            'if(n==4 && !strcmp(a[1],"--audio")){puts(launch::audioInterfaces(0,a[2],a[3]).c_str());return 0;}'
            'if(n==4 && !strcmp(a[1],"--boot-gate")){launch::GpuEvidence e;e.ready=true;'
            'e.generation=1;e.renderer=a[2];e.bootSlot=1;e.bootDevice=1;e.bootDigest=std::string(64,\'a\');'
            'e.requestedAuto=!strcmp(a[3],"auto");puts(launch::bootReadbackEligible(e)?"yes":"no");return 0;}'
            'return n==6?launch::run(a[1],a[2],a[3],a[4],a[5]):2;}\n')
        subprocess.run(['c++', '-std=c++17', '-g', '-fsanitize=address,undefined', '-no-pie',
                        '-Wno-deprecated-declarations', '-I'+str(ROOT/'chromium/runtime'),
                        str(root/'main.cc'), '-pthread', '-ldl', '-lz', '-lsqlite3',
                        '-o', str(cls.worker)], check=True)
        cls.ca = root/'cert.pem'
        key = root/'key.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-subj', '/CN=localhost', '-addext', 'subjectAltName=IP:127.0.0.1',
                        '-days', '1', '-keyout', key, '-out', cls.ca], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)/'work'
        self.diag = self.work/'diagnostics'
        self.diag.mkdir(parents=True, mode=0o700)
        self.work.chmod(0o700)
        self.assets = Path(tmp.name)/'assets'
        cert = self.assets/'browser-runtime/etc/ssl/certs/ca-certificates.crt'
        cert.parent.mkdir(parents=True)
        cert.write_bytes(self.ca.read_bytes())
        self.epoch = uuid.uuid4().hex
        self.consent = self.diag/'launch-consent'
        self.private(self.consent, self.epoch)
        self.private(self.diag/'device-consent-v2', 'v2 on '+self.epoch)
        self.private(self.assets/'browser-log-upload.json', json.dumps(
            dict(endpoint='https://cdn.ls-jl.cn/api/logs', token='test-only'*5)))
        self.private(self.assets/'browser-app.json', '{"version":"1.1.0"}')
        self.rows = []
        self.policy = self.work/'auto-network.v1'
        self.hold_response = False
        self.response = (201, b'{"ok":true}', {})
        case = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                data = gzip.decompress(self.rfile.read(int(self.headers['Content-Length'])))
                case.rows.append((time.monotonic(), json.loads(data), data, dict(self.headers)))
                if case.hold_response:
                    self.connection.settimeout(6)
                    self.connection.recv(1)
                    return
                status, body, headers = case.response
                self.send_response(status)
                self.send_header('Content-Length', str(len(body)))
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(self.ca, Path(self.tmp.name)/'key.pem')
        self.server.socket = tls.wrap_socket(self.server.socket, server_side=True)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    @staticmethod
    def private(path, value):
        path.write_text(value)
        path.chmod(0o600)

    def launch(self, *, grant=True, code=None):
        if grant:
            self.private(self.policy, 'allow')
        host, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        code = code or uuid.uuid4().hex
        self.proc = subprocess.Popen([self.worker, self.work, self.assets, code, self.epoch,
                                     f'https://127.0.0.1:{self.server.server_port}/api/logs'],
                                    stdin=child)
        child.close()
        self.addCleanup(self.proc.wait, 8)
        self.addCleanup(host.close)
        return host, code

    def wait(self, predicate, seconds=8):
        deadline = time.monotonic()+seconds
        while not predicate() and time.monotonic()<deadline:
            time.sleep(.04)
        self.assertTrue(predicate())

    def test_policy_after_browser_start_uses_only_the_bound_session(self):
        session, code = uuid.uuid4().hex, uuid.uuid4().hex
        self.private(self.work/'browser-session', session)
        self.private(self.work/'launch-bind.v1', code+session)
        self.private(self.work/'gpu-profile', 'cpu-fallback')
        self.private(self.assets/'browser-launch-contract.json', json.dumps(dict(runtime_manifest_sha256='a'*64)))
        wrong, _ = self.launch()
        self.assertNotEqual(self.proc.wait(5),0)
        wrong.close()
        self.assertEqual(self.rows,[])
        meter=self.work/'launch-input.v1'
        size=int(subprocess.check_output([self.worker,'--meter-size'],timeout=5))
        self.private(meter,'\0'*size)
        inode=meter.stat().st_ino
        host,_=self.launch(code=code)
        host.send(struct.pack('=Q', time.monotonic_ns()-1000000000))
        self.wait(lambda: len(self.rows)>=1)
        subprocess.run([self.worker,'--trace',self.work,session],check=True,timeout=5)
        self.wait(lambda:any(row[1]['report']=='gpu-startup' for row in self.rows))
        first=next(row[1] for row in self.rows if row[1]['report']=='gpu-startup')
        self.assertIn('timeout',[e['result'] for r in first['gpu_trace'] for e in r['events']])
        self.assertEqual(meter.stat().st_ino,inode)
        host.close()
        self.assertEqual(self.proc.wait(5),0)

    def test_gpu_probe_reason_survives_log_noise_and_is_bound_to_the_session(self):
        session=uuid.uuid4().hex
        journal=self.work/'gpu-owner-state'
        self.private(self.work/'gpu-profile','cpu-fallback')
        self.private(self.work/'chromium.log','unrelated renderer output\n'*4096)
        def outcome():
            return subprocess.check_output([self.worker,'--outcome',self.work,session],
                                           text=True,timeout=5).strip() or None
        for owner,reason,expected in ((session,'probe-gbm-device','probe-gbm-device'),
                                      (session,'probe-dmabuf-scanout','probe-dmabuf-scanout'),
                                      ('0'*32,'probe-gbm-device',None),
                                      (session,'/private/path',None)):
            with self.subTest(reason=reason,expected=expected):
                self.private(journal,f'[owner]\nsession={owner}\ngeneration=1\nreason={reason}\n')
                self.assertEqual(outcome(),expected)
        self.private(journal,f'session={session}\ngeneration=1\nreason=probe-gbm-device\nreason=probe-egl-config\n')
        self.assertIsNone(outcome())
        self.private(journal,f'session={session}\ngeneration=2\nreason=probe-gbm-device\n')
        self.assertIsNone(outcome())

    def begin_beta(self):
        self.private(self.consent, self.epoch)
        self.private(self.assets/'browser-log-upload.json', json.dumps(
            dict(endpoint='https://cdn.ls-jl.cn/api/logs', token='test-only'*5)))
        self.private(self.assets/'browser-app.json', '{"version":"1.0.12"}')
        self.private(self.assets/'browser-launch-contract.json', json.dumps(dict(runtime_manifest_sha256='a'*64)))
        host, code = self.launch()
        self.wait(lambda: (self.work/'launch-input.v1').exists())
        return host,code

    def test_auto_requires_exact_private_grant(self):
        for value in (None, '', 'allow\n', 'allow\0', 'deny', 'allow'):
            with self.subTest(value=value):
                if value is not None:
                    self.private(self.policy, value)
                if value == 'allow':
                    self.policy.chmod(0o644)
                host, _ = self.launch(grant=False)
                self.assertEqual(self.proc.wait(2), 2)
                host.close()
                self.assertFalse((self.work/'launch-input.v1').exists())
                self.assertFalse((self.diag/'launch-rate.sqlite').exists())
        self.assertFalse(self.rows)

    def test_auto_replacement_before_click_is_terminal(self):
        host, _ = self.begin_beta()
        replacement = self.work/'replacement'
        for value in ('deny', 'allow'):
            self.private(replacement, value)
            replacement.replace(self.policy)
        self.assertEqual(self.proc.wait(2), 0)
        self.assertFalse((self.work/'launch-input.v1').exists())
        self.assertFalse(self.rows)
        host.close()

    def test_auto_revoke_stops_sampling_and_pending_post(self):
        self.hold_response = True
        host, _ = self.begin_beta()
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.wait(lambda: len(self.rows)==1)
        self.policy.unlink()
        self.wait(lambda: not (self.work/'launch-input.v1').exists(), seconds=1)
        self.assertEqual(self.proc.wait(3), 0)
        self.assertEqual(len(self.rows), 1)
        host.close()

    def test_real_minute(self):
        host,code=self.begin_beta()
        session = uuid.uuid4().hex
        self.private(self.work/'browser-session', session)
        self.private(self.work/'gpu-profile', 'cpu-fallback')
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.wait(lambda: len(self.rows)>=1)
        self.private(self.work/'chromium.log',
                     '[1:1:ERROR:alsa_output.cc:301] Failure preparing stream (private pcm https://example.invalid)\n')
        subprocess.run([self.worker,'--trace',self.work,session],check=True,timeout=5)
        self.wait(lambda: any(p['report']=='gpu-startup' for _,p,_,_ in self.rows))
        first=next(p for _,p,_,_ in self.rows if p['report']=='gpu-startup')
        self.assertLess(first['elapsed_ms'],10000)
        self.assertIn('timeout',[e['result'] for r in first['gpu_trace'] for e in r['events']])
        self.assertFalse(first['first_frame'])
        self.wait(lambda: len(self.rows)==4,seconds=67)
        self.assertEqual(self.proc.wait(timeout=5),0)
        host.close()
        self.assertEqual([p['segment'] for _, p, _, _ in self.rows], list(range(4)))
        self.assertEqual(len({p['event_id'] for _, p, _, _ in self.rows}), 4)
        for t, p, body, headers in self.rows:
            self.assertEqual(p['feedback_code'], code)
            self.assertEqual((p['app_version'],p['diagnostic_schema'],p['build']),('1.0.12',2,'a'*16))
            self.assertIn('observed_board',p)
            self.assertEqual(headers['Content-Type'], 'application/gzip')
            for field in [b'Cookie', b'test-only', b'https://', b'touch_x', b'serial_number',session.encode()]:
                self.assertNotIn(field, body)
        summary = self.rows[0][1]
        self.assertGreater(summary['page_size'],0)
        self.assertIn('libc',summary)
        audio=self.rows[2][1]['audio']
        self.assertIn('playback-prepare-failed',audio['observed'])
        self.assertFalse(audio['microphone_tested'])
        self.assertEqual(set(self.rows[3][1]['input']),
                         {'seat_ready','disconnect','raw_down','weston_down','weston_cancel','first_blocked_down'})
        self.assertFalse(list(self.diag.glob('launch-????????????????????????????????')))
        self.assertFalse((self.work/'launch-input.v1').exists())

    def test_beta_priority_and_missing_startup_segment_status(self):
        host,code=self.begin_beta()
        self.response=(429,b'{}',{'Retry-After':'90'})
        host.send(struct.pack('=Q',time.monotonic_ns()))
        self.wait(lambda: len(self.rows)==1)
        # A busy/broken storage transaction for seq 1 must not make it count as
        # queued when independently persisted audio and touch segments succeed.
        path=self.diag/('launch-'+code)
        with sqlite3.connect(path) as db:
            db.execute("create trigger fail_gpu before insert on segments when new.seq=1 "
                       "begin select raise(abort,'injected storage failure'); end")
        host.close()
        self.assertEqual(self.proc.wait(5),0)

        status=(self.diag/'launch-status').read_text().split(':')
        self.assertEqual(status[1:],['4','3','0','storage'])
        with sqlite3.connect(path) as db:
            self.assertEqual([r[0] for r in db.execute('select seq from segments order by seq')],[0,2,3])
            db.execute("drop trigger fail_gpu")
            db.execute("update segments set retry=0")
            db.execute('insert into segments values(1,?,?,strftime("%s","now"),0,0)',
                       (self.epoch,'{"report":"gpu-startup","event_id":"old-gpu"}'))
        rate=self.diag/'launch-rate.sqlite'
        # Retry gating remains tested separately. A fresh host opens the same
        # spool (including the low-priority rows) and prefers the GPU packet.
        rate.unlink(missing_ok=True)
        self.response=(201,b'{"ok":true}',{})
        self.rows.clear()
        next_host,_=self.launch()
        self.wait(lambda: len(self.rows)>=1)
        self.assertEqual(self.rows[0][1]['event_id'],'old-gpu')
        next_host.close()
        self.assertEqual(self.proc.wait(5),0)

    def test_audio_hardware_inventory_never_copies_names_or_pcm_owner(self):
        proc=self.work/'asound'
        status=proc/'card1/pcm0c/sub0/status'
        status.parent.mkdir(parents=True)
        (proc/'pcm').write_text("01-00: secret device PDM : private label : capture 1\n"
                                "00-00: private playback I2S : playback 2\n")
        status.write_text("state: RUNNING\nowner_pid: 123456789\n")
        raw=subprocess.check_output([self.worker,'--audio',proc,self.work/'no-dev'],text=True,timeout=5)
        audio=json.loads(raw)
        self.assertNotIn('private',raw)
        self.assertNotIn('123456789',raw)
        pdm=audio['alsa_cards'][0]
        self.assertEqual(pdm['interface'],'pdm')
        self.assertEqual(pdm['capture'],dict(substreams=1,node=False,system_sub0_state='RUNNING'))
        self.assertFalse(audio['microphone_tested'])

    def test_boot_readback_requires_actual_auto_cpu_unavailable_presentation(self):
        for renderer,mode,expected in (('cpu-unavailable','auto','yes'),('cpu-off','off','no'),
                                       ('cpu-unavailable','required','no'),('cpu-fallback','auto','no'),
                                       ('gpu','auto','no')):
            with self.subTest(renderer=renderer,mode=mode):
                self.assertEqual(subprocess.check_output(
                    [self.worker,'--boot-gate',renderer,mode],text=True,timeout=5).strip(),expected)

    def test_audio_readback_accepts_only_bounded_playback_pcm(self):
        for path, endpoint in (('/dev/snd/pcmC0D3p',[0,3]),('/dev/snd/pcmC31D127p',[31,127]),
                               ('/dev/snd/pcmC0D3c',None),('/dev/snd/pcmC00D3p',None),
                               ('/dev/snd/pcmC0D128p',None),('/dev/snd/pcmC0D3p (deleted)',None)):
            with self.subTest(path=path):
                raw=subprocess.check_output([self.worker,'--pcm',path],text=True,timeout=5)
                self.assertNotIn('/dev/',raw)
                playback=json.loads(raw)
                self.assertEqual(playback['playback_pcm'],endpoint)
                self.assertIsNone(playback['master_switch'])

    def test_boot_mismatch_upload_uses_separate_packet_after_cpu_presentation(self):
        host, code = self.begin_beta()
        session = uuid.uuid4().hex
        self.private(self.work/'browser-session', session)
        self.private(self.work/'gpu-owner-state', f'[owner]\nsession={session}\ngeneration=1\nreason=stock-boot-mismatch\n')
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.wait(lambda: len(self.rows) >= 1)
        subprocess.run([self.worker,'--witness',self.work,session],check=True,timeout=5)
        self.wait(lambda: any(row[1]['report']=='gpu-startup' for row in self.rows))
        self.assertTrue(all(b'd'*64 not in row[2] for row in self.rows))
        self.private(self.work/'browser-ready', session)
        subprocess.run([self.worker,'--presented',self.work,session],check=True,timeout=5)
        self.wait(lambda: any(row[1]['report']=='boot-evidence' for row in self.rows))
        _, packet, raw, _ = next(row for row in self.rows if row[1]['report']=='boot-evidence')
        self.assertEqual((packet['feedback_code'], packet['segment'], packet['generation']), (code,4,1))
        self.assertEqual(packet['boot']['sha256'], 'd'*64)
        self.assertEqual(packet['boot']['fragment'], 'no-reviewed-code-range')
        self.assertIsNone(packet['boot']['fit_default_kernel_declared_sha256'])
        for field in (session.encode(),b'/dev/',b'boot_device',b'kernel_payload',b'18446744073709551615'):
            self.assertNotIn(field,raw)
        host.close()
        self.assertEqual(self.proc.wait(5),0)

    def test_guest_and_unknown_consent(self):
        self.consent.unlink()
        host, _ = self.launch()
        self.assertNotEqual(self.proc.wait(5), 0)
        host.close()
        self.private(self.consent, self.epoch)
        (self.work/'chromium').mkdir()
        with sqlite3.connect(self.work/'chromium/browser.sqlite3') as db:
            db.executescript("pragma user_version=1; create table meta(key,value);"
                             "insert into meta values('session_profile_mode','guest');")
        self.launch()
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows, [])

    def test_limited_and_early_exit(self):
        self.response = (429, b'{}', {'Retry-After':'90'})
        host, code = self.launch()
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.wait(lambda: len(self.rows)==1)
        time.sleep(1.2)
        host.close()
        self.assertEqual(self.proc.wait(5), 0)
        with sqlite3.connect(self.diag/('launch-'+code)) as db:
            rows = list(db.execute('select seq,body,retry from segments order by seq'))
        self.assertEqual([r[0] for r in rows], [0,1,2,3])
        self.assertEqual(json.loads(rows[0][1])['event_id'], self.rows[0][1]['event_id'])
        self.assertTrue(json.loads(rows[-1][1])['early_exit'])
        self.assertGreater(rows[0][2], time.time()+80)
        self.assertEqual(len(self.rows), 1)

    def test_revoke(self):
        host, _ = self.launch()
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.wait(lambda: len(self.rows)==1)
        self.private(self.consent, 'off')
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.assertEqual(self.proc.wait(5), 0)
        self.assertEqual(len(self.rows), 1)

    def test_beta_epoch_cannot_enable_upload_in_non_beta_package(self):
        self.epoch = 'beta-' + self.epoch
        self.private(self.consent, self.epoch)
        self.launch()
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows, [])

    def manual(self):
        host, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        code, epoch = uuid.uuid4().hex, uuid.uuid4().hex
        self.private(self.diag/'manual-upload', epoch)
        self.private(self.diag/'manual-job', code)
        self.proc = subprocess.Popen([self.worker, '--manual', self.work, self.assets, code, epoch,
            f'https://127.0.0.1:{self.server.server_port}/api/logs'], stdin=child)
        child.close()
        self.addCleanup(self.proc.wait, 8)
        self.addCleanup(host.close)
        return host, code

    def test_packaged_roots_reject_local_test_issuer_before_post(self):
        hello = threading.Event()
        self.server.socket.context.set_servername_callback(lambda *_: hello.set())
        cert = self.assets/'browser-runtime/etc/ssl/certs/ca-certificates.crt'
        cert.write_bytes((ROOT/'assets/certs/ca-certificates.crt').read_bytes())
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=1001'], check=True)
        host, code = self.manual()
        self.assertTrue(hello.wait(8), 'No TLS attempt reached the loopback server')
        self.wait(lambda: (self.diag/'manual-status').read_text().startswith(code[:8]+':waiting:'))
        host.close()
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows, [])

    def test_manual_upload_without_auto_consent_or_browser(self):
        self.private(self.diag/'device-consent-v2', 'v2 off '+self.epoch)
        self.private(self.consent, 'off')
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: supervisor-start-failed'], check=True)
        subprocess.run([self.worker, '--append-log', self.work, 'Pen GPU text=secret https://example.invalid'], check=True)
        host, code = self.manual()
        self.wait(lambda: len(self.rows)==1)
        self.assertEqual(self.proc.wait(5), 0)
        report = self.rows[0][1]
        self.assertEqual(report['kind'], 'runtime_log_v1')
        self.assertEqual(report['feedback_code'], code)
        self.assertIn('supervisor-start-failed', report['log'])
        self.assertNotIn(b'secret', self.rows[0][2])
        self.assertNotIn(b'https://', self.rows[0][2])
        self.assertTrue((self.diag/'manual-status').read_text().startswith(code[:8]+':success:'))
        self.assertEqual((self.diag/'device-consent-v2').read_text(), 'v2 off '+self.epoch)
        host.close()

    def test_record_clear_discards_partial_line_and_pending_count(self):
        with subprocess.Popen([self.worker, '--record', self.work], stdin=subprocess.PIPE) as process:
            process.stdin.write(b'console omitted\nPen local: code=101\nPen local: code=')
            process.stdin.flush()
            segment = self.work/'run-logs'/'segment-1'
            self.wait(lambda: segment.exists() and 'code=101' in segment.read_text())
            subprocess.run([self.worker, '--clear-log', self.work], check=True)
            process.communicate(b'102\nPen local: code=103\n', timeout=5)
            self.assertEqual(process.returncode, 0)
            text = segment.read_text()
            self.assertIn('code=103', text)
            self.assertNotIn('code=102', text)
            self.assertNotIn('code=101', text)
            self.assertNotIn('omitted_records', text)

    def test_record_process_preserves_crash_output_and_no_network(self):
        process = subprocess.Popen([self.worker, '--record', self.work], stdin=subprocess.PIPE)
        process.stdin.write(b'Pen local: supervisor-start-failed\nconsole https://private.invalid/ secret\n')
        process.stdin.close()
        self.assertEqual(process.wait(5), 0)
        rows = list((self.work/'run-logs').glob('segment-*'))
        text = ''.join(p.read_text() for p in rows)
        self.assertIn('supervisor-start-failed', text)
        self.assertNotIn('secret', text)
        self.assertEqual(self.rows, [])

    def test_manual_clear_blocks_legacy_evidence_and_old_records(self):
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=101'], check=True)
        subprocess.run([self.worker, '--clear-log', self.work], check=True)
        self.private(self.work/'chromium.log', 'Pen audio backend: firmware ALSA binding unavailable\n')
        self.assertEqual(int(subprocess.check_output([self.worker, '--audio-findings', self.work])), 0)
        host, _ = self.manual()
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertIn(':empty:', (self.diag/'manual-status').read_text())
        self.assertEqual(self.rows, [])
        host.close()
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=102'], check=True)
        host, _ = self.manual()
        self.assertEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows[0][1]['log'], 'Pen local: code=102\n')
        host.close()

    def test_manual_paused_upload_uses_only_retained_records(self):
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=101'], check=True)
        subprocess.run([self.worker, '--pause-log', self.work], check=True)
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=102'], check=True)
        host, _ = self.manual()
        self.assertEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows[0][1]['log'], 'Pen local: code=101\n')
        host.close()

    def test_manual_clear_cancels_pending_retry(self):
        self.response = (429, b'{}', {'Retry-After':'90'})
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=101'], check=True)
        subprocess.run([self.worker, '--pause-log', self.work], check=True)
        host, code = self.manual()
        self.wait(lambda: len(self.rows)==1)
        subprocess.run([self.worker, '--clear-log', self.work], check=True)
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertIn(':cancelled:', (self.diag/'manual-status').read_text())
        self.assertFalse((self.diag/('launch-'+code)).exists())
        host.close()

    def test_manual_cancel_during_rate_limit_preserves_local_log(self):
        self.response = (429, b'{}', {'Retry-After':'90'})
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: failure'], check=True)
        host, code = self.manual()
        self.wait(lambda: len(self.rows)==1)
        host.close()
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertIn(':cancelled:', (self.diag/'manual-status').read_text())
        self.assertFalse((self.diag/('launch-'+code)).exists())
        self.assertTrue(list((self.work/'run-logs').glob('segment-*')))

    def test_manual_full_ring_is_not_limited_to_legacy_summary_size(self):
        subprocess.run([self.worker, '--fill-log', self.work], check=True, timeout=15)
        host, _ = self.manual()
        self.wait(lambda: len(self.rows)==1)
        self.assertEqual(self.proc.wait(5), 0)
        report = self.rows[0][1]
        self.assertEqual(report['app_version'], '1.1.0')
        self.assertGreater(report['log_bytes'], 1900*1024)
        self.assertLessEqual(report['log_bytes'], 2*1024**2)
        self.assertIn('generation=699 ', report['log'])
        self.assertNotIn('generation=0 ', report['log'])
        host.close()

    def test_manual_retry_keeps_snapshot_and_event(self):
        self.response = (503, b'{}', {})
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=1001'], check=True)
        host, code = self.manual()
        self.wait(lambda: len(self.rows)==1 and (self.diag/'manual-status').read_text().endswith(':503'))
        original = self.rows[0][2]
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=1002'], check=True)
        self.response = (201, b'{"ok":true}', {})
        self.wait(lambda: len(self.rows)==2, seconds=22)
        self.assertEqual(self.proc.wait(5), 0)
        self.assertEqual(original, self.rows[1][2])
        host.close()

    def test_legacy_auto_grant_does_not_replace_v2_consent(self):
        (self.diag/'device-consent-v2').unlink()
        self.private(self.assets/'browser-log-upload.json', json.dumps(
            dict(endpoint='https://cdn.ls-jl.cn/api/logs', token='test-only'*5, startup_policy='beta-auto-v1')))
        host, _ = self.launch()
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows, [])
        host.close()

    def test_audio_findings_follow_bounded_logs_not_stale_legacy_file(self):
        self.private(self.work/'chromium.log', '[1:1:ERROR:audio_manager_linux.cc:1] Pen audio backend: firmware ALSA binding unavailable\n')
        subprocess.run([self.worker, '--append-log', self.work,
            'Pen audio backend: firmware ALSA with firmware PCM plugins'], check=True)
        subprocess.run([self.worker, '--append-log', self.work,
            '[1:1:ERROR:alsa_output.cc:1] Failure preparing stream (private endpoint)'], check=True)
        value = int(subprocess.check_output([self.worker, '--audio-findings', self.work], text=True))
        self.assertTrue(value & (1 << 0))
        self.assertTrue(value & (1 << 3))
        self.assertFalse(value & (1 << 1))

    def test_manual_admission_evicts_oldest_report_without_exceeding_budget(self):
        for index in range(3):
            path = self.diag/(str(uuid.uuid4())+'.json.gz')
            path.write_bytes(gzip.compress(b'{"kind":"server_issue"}'))
            path.chmod(0o600)
            os.utime(path, (time.time()-30+index, time.time()-30+index))
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: supervisor-start-failed'], check=True)
        host, _ = self.manual()
        self.wait(lambda: len(self.rows)==1)
        self.assertEqual(self.proc.wait(5), 0)
        self.assertEqual(len(list(self.diag.glob('*.json.gz'))), 2)
        host.close()

    def test_previous_failure_can_upload_before_browser_start_and_is_not_duplicated(self):
        session = uuid.uuid4().hex
        self.private(self.work/'browser-exit.json', json.dumps(dict(reason='crash',code=139,session=session,everReady=True)))
        host, _ = self.launch()
        self.wait(lambda: len(self.rows)==1 and (self.diag/'launch-status').exists() and
            (self.diag/'launch-status').read_text().split(':')[3]=='32')
        self.assertEqual(self.rows[0][1]['report'], 'previous-failure')
        self.assertEqual(self.rows[0][1]['previous_code'], 139)
        self.assertNotIn(session.encode(), self.rows[0][2])
        host.close()
        self.assertEqual(self.proc.wait(5), 0)
        again, _ = self.launch()
        time.sleep(.3)
        again.close()
        self.assertEqual(self.proc.wait(5), 0)
        self.assertEqual(len(self.rows), 1)

    def test_controlled_exit_does_not_become_a_crash_report(self):
        self.private(self.work/'browser-exit.json', json.dumps(dict(reason='crash',code=74,session=uuid.uuid4().hex)))
        host, _ = self.launch()
        time.sleep(.3)
        host.close()
        self.assertEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows, [])

    def test_guest_manual_is_session_only_and_never_retains_failed_report(self):
        (self.work/'chromium').mkdir()
        with sqlite3.connect(self.work/'chromium/browser.sqlite3') as db:
            db.executescript("pragma user_version=1; create table meta(key,value);"
                "insert into meta values('session_profile_mode','guest');")
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: code=1001'], check=True)
        session = uuid.uuid4().hex
        self.private(self.work/'browser-session', session)
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: browser-session='+session], check=True)
        subprocess.run([self.worker, '--append-log', self.work, 'Pen local: supervisor-start-failed'], check=True)
        self.response = (401, b'{}', {})
        host, code = self.manual()
        self.wait(lambda: len(self.rows)==1)
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertTrue(self.rows[0][1]['guest'])
        self.assertNotIn('code=1001', self.rows[0][1]['log'])
        self.assertFalse((self.diag/('launch-'+code)).exists())
        host.close()


if __name__ == '__main__':
    unittest.main()
