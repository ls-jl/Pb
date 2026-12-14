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
"""Execute the real process-loss checker with fake CDP/device IO, without builds."""
import hashlib
import json
from pathlib import Path
import shlex
import sys
import tempfile
from types import SimpleNamespace
import unittest
from launch_archive_fixture import seal_launch_fixture
from unittest.mock import patch

from PIL import Image

import cdp_client
import miniapp_rotation_trial as trial
import native_gpu_loss_checks as loss
from native_profile_geometry import ProfileGeometry
from native_renderer_evidence import WIRE,decode_renderer
from native_stock_gpu_guard import NativeStockGpuGuard


SESSION='a'*32
URL='http://127.0.0.1:49153/gpu-recovery.html'
START='http://127.0.0.1:49153/rotation-seat.html?gpu=1'


class Device:
    def __init__(self,output,geometry,bad=None):
        self.output,self.geometry,self.bad=output,geometry,bad
        self.url=URL;self.fault=False;self.requests=0;self.clicks=0;self.frames=20;self.now=0.
        self.calls=[];self.closed=0;self.navigations=0
        self.owner={'pid':'41','starttime':'88'}
        self.journal=dict(boot='boot',session=SESSION,generation='1',pid='50',birth='90',phase='ready')
        self.guard=SimpleNamespace(receipt={},journal=lambda:dict(self.journal),verify_active=self.admit)
        self.admissions=[]

    def admit(self,session,mode):
        self.admissions.append((session,mode))
        assert session==SESSION and mode=='native'

    def clock(self):
        self.now+=.25
        return self.now

    def wire(self,sequence=None,epoch=None,pending=False):
        after=self.fault
        sequence=sequence or (3 if after else 1)
        if self.bad=='stale-record' and after and not pending:sequence=1
        epoch=epoch or (2 if after else 1)
        browser=46 if after and self.bad=='browser' else 42
        birth=100 if browser==46 else 99
        kind,flags=(0,1022) if pending else (1,510)
        if self.bad=='gpu-mali':kind,flags=2,382
        if after and self.bad=='fallback':kind,flags=4,1535
        return WIRE.pack(b'PNRS',1,96,kind,flags,1,browser,birth,41,epoch,88,
            SESSION.encode(),sequence,10000+sequence)

    def page(self):
        self.frames+=20
        return dict(token='reload' if self.fault and self.bad=='reload' else 'same',url=self.url,
            builds=2 if self.fault else 1,lost=int(self.fault),restored=int(self.fault),
            frames=20 if self.fault and self.bad=='no-frames' else self.frames,
            error='',renderer='Mali-G52',trusted=not (self.fault and self.bad=='untrusted'),
            clicks=self.clicks,width=self.geometry.width,height=self.geometry.height-self.geometry.toolbar,
            canvas=dict(x=20,y=min(200,self.geometry.height-self.geometry.toolbar-96),width=96,height=96))

    def get_json(self,url):
        if url.endswith('/json/version'):return {'webSocketDebuggerUrl':'browser'}
        assert url.endswith('/json/list')
        return [dict(type='page',id='target',url=self.url,webSocketDebuggerUrl='page')]

    def client(self,target):
        device=self
        class Client:
            def call(self,method,params=None):
                if method=='Runtime.evaluate':return {'result':{'value':device.page()}}
                if method=='Page.navigate':
                    assert params=={'url':URL};device.url=URL;device.navigations+=1;return {}
                assert target=='browser' and method=='Browser.crashGpuProcess'
                device.requests+=1
                assert device.requests==1
                if device.bad!='no-recovery':device.fault=True
                if device.bad=='module-owner':device.journal['birth']='91'
                return {}
            def close(self):pass
        return Client()

    def scope(self,mode):
        assert mode=='scoped'
        browser=46 if self.fault and self.bad=='browser' else 42
        gpu=45 if self.fault and self.bad!='same-gpu' else 43
        weston=47 if self.fault and self.bad=='weston' else 44
        rows=[dict(role='browser',pid=browser,birth='100' if browser==46 else '99'),
            dict(role='gpu',pid=gpu,birth='77' if gpu==45 else '66'),
            dict(role='weston',pid=weston,birth='56' if weston==47 else '55')]
        if self.bad=='missing-weston':rows=rows[:2]
        return {'processes':rows}

    def shell(self,command):
        self.calls.append(command)
        parts=shlex.split(command)
        if command.startswith('stat -c %a:%u:%s '):return '600:0:96'
        if command.startswith('od -An -tx1 -v '):return self.wire().hex()
        if command.startswith('tail -n 1000 ') or command.startswith('tail -c 1048576 '):
            record=decode_renderer(self.wire())
            if self.bad=='missing-jsapi':return ''
            return ('browser renderer observed session='+record['session']+' status='+record['status']+
                ' generation=1 epoch='+str(record['presentation_epoch'])+' sequence='+record['sequence'])
        if command.startswith('if ') and '/userdata/applog/YD_PEN_APP.log.0' in command:return ''
        if command.startswith('cat /work/') or command.startswith('cat '+trial.WORK+'/'):
            name=parts[-1].rsplit('/',1)[-1]
            if name in ('browser-session','browser-ready'):
                return 'b'*32 if self.fault and self.bad=='session' else SESSION
            if name=='gpu-profile':return 'gpu'
            if name=='input-enabled':return '1'
        if command.startswith('readlink /proc/'):
            pid=command.split('/')[2]
            return trial.RUNTIME+('/browser-supervisor' if pid=='41' else '/pen_browser')
        if command.startswith('cat /proc/'):
            pid=command.split('/')[2]
            if command.endswith('2>/dev/null || true') and pid=='43' and self.fault and self.bad!='same-gpu':return ''
            if command.endswith('/limits'):return 'Max core file size        0        0        bytes'
            birth={'41':'88','42':'99','43':'66','45':'77','46':'100'}[pid]
            if self.bad=='stale-gpu' and pid=='43':birth='67'
            if self.bad=='supervisor' and self.fault and pid=='41':birth='89'
            return pid+' (actor) S '+'0 '*18+birth
        if command.startswith('tr '):
            pid=command.split('/proc/')[1].split('/')[0]
            return ('--type=gpu-process' if pid in ('43','45') else
                '--pen-session='+SESSION+' --pen-control-generation=1')
        if command.startswith('awk '):return '42'
        raise AssertionError('Unexpected device IO: '+command)

    def inject(self,command):
        target='tap '+' '.join(map(str,self.geometry.raw(*self.geometry.fixture_write())))
        if command==target:self.clicks+=1

    def capture(self,label):
        if self.bad=='missing-pixels' and self.fault:return
        width,height=self.geometry.width,self.geometry.height
        size=(height,width) if self.geometry.rotation in (90,270) else (width,height)
        image=Image.new('RGB',size)
        top=min(240,height-self.geometry.toolbar-28)
        rgb=(230,153,51) if self.fault else (51,153,230)
        if self.bad=='cached-pixels' and self.fault:rgb=(51,153,230)
        for x,y in ((60,top),(68,top+8),(76,top+16)):
            point=trial.scanout_point(x,self.geometry.toolbar+y,width,height,self.geometry.rotation)
            image.putpixel(point,rgb)
        image.save(self.output/(label+'.png'))

    def recording(self,*args):
        device=self
        class Recording:
            def close(self):
                device.closed+=1
                initial=device.wire(1,1)
                final=device.wire()
                raw=initial+device.wire(2,2,True)+final
                if device.bad=='missing-lost':raw=initial+final
                return {'completed':True},raw
        return Recording()


class CheckerTests(unittest.TestCase):
    def execute(self,device,wrapper=False,legacy=False,serial='MEA2300009007113'):
        with patch.object(loss,'get_json',side_effect=device.get_json), \
                patch.object(loss,'Client',side_effect=device.client), \
                patch.object(loss,'RendererRecording',side_effect=device.recording), \
                patch.object(loss.time,'monotonic',side_effect=device.clock), \
                patch.object(loss.time,'sleep'), \
                patch.object(cdp_client,'get_json',side_effect=device.get_json), \
                patch.object(cdp_client,'Client',side_effect=device.client):
            evidence={}
            if wrapper:
                device.url=START
                g=device.geometry
                current=dict(mode='native',session=SESSION,owner=device.owner,
                    width=g.width,height=g.height,rotation=g.rotation,crop=g.crop)
                trial.run_native_stock_gpu_loss('endpoint',device.shell,device.inject,current,evidence,
                    device.capture,device.scope,device.guard,serial,'observer','remote',device.output,None)
            else:
                loss.run_gpu_loss_checks('endpoint',URL,device.shell,device.inject,'/work',trial.RUNTIME,
                    device.owner,SESSION,evidence,device.capture,device.scope,'serial','observer','remote',device.output,None,
                    **({} if legacy else {'geometry':device.geometry}))
            return evidence

    def test_actual_y02_checker_and_navigation_with_measured_geometry(self):
        with tempfile.TemporaryDirectory() as directory:
            device=Device(Path(directory),ProfileGeometry(936,280,270,(0,280,0,936)))
            evidence=self.execute(device,wrapper=True)
            result=evidence['native_gpu_loss']
            self.assertTrue(result['verified'] and result['native_owner_preserved'])
            self.assertEqual((device.requests,device.closed,device.navigations),(1,1,1))
            self.assertEqual(device.admissions,[(SESSION,'native')]*2)
            self.assertEqual(result['recovered']['pixels']['points'],[(252,875),(260,867),(268,859)])
            self.assertEqual(result['fault_kind'],'gpu-process-loss')
            self.assertFalse(result['kernel_fatal_recovery_accepted'])

    def test_actual_orange_checker_and_wrapper_use_its_measured_geometry(self):
        with tempfile.TemporaryDirectory() as directory:
            device=Device(Path(directory),ProfileGeometry(960,266,270,(113,378,0,960)))
            evidence=self.execute(device,wrapper=True,serial='MEB0400008900794')
            result=evidence['native_gpu_loss']
            self.assertTrue(result['verified'] and result['native_owner_preserved'])
            self.assertEqual((device.requests,device.closed,device.navigations),(1,1,1))
            self.assertEqual(result['recovered']['pixels']['points'],[(238,899),(246,891),(254,883)])

    def test_orange_clipped_canvas_is_rejected_before_any_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            device=Device(Path(directory),ProfileGeometry(960,266,270,(113,378,0,960)))
            original=device.page
            device.page=lambda:dict(original(),canvas=dict(x=20,y=200,width=96,height=96))
            with self.assertRaisesRegex(AssertionError,'canvas does not match'):
                self.execute(device,wrapper=True,serial='MEB0400008900794')
            self.assertEqual(device.requests,0)

    def test_existing_y07_caller_without_new_arguments(self):
        with tempfile.TemporaryDirectory() as directory:
            device=Device(Path(directory),ProfileGeometry(568,1210,180,(0,568,0,1210)))
            self.assertTrue(self.execute(device,legacy=True)['native_gpu_loss']['verified'])
            self.assertEqual(device.requests,1)

    def test_mali_only_status_cannot_authorize_a_gpu_process_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            device=Device(Path(directory),ProfileGeometry(936,280,270,(0,280,0,936)),'gpu-mali')
            with self.assertRaises(AssertionError):
                self.execute(device,wrapper=True)
            self.assertEqual(device.requests,0)

    def test_actual_checker_rejects_missing_recovery_and_identity_evidence(self):
        for bad in ('reload','untrusted','no-frames','no-recovery','missing-pixels','cached-pixels',
                'missing-jsapi','missing-lost','stale-record','same-gpu','browser','weston',
                'missing-weston','stale-gpu','supervisor','session','fallback','module-owner'):
            with self.subTest(bad=bad),tempfile.TemporaryDirectory() as directory:
                device=Device(Path(directory),ProfileGeometry(936,280,270,(0,280,0,936)),bad)
                with self.assertRaises((AssertionError,FileNotFoundError)):
                    self.execute(device,wrapper=True)
                self.assertLessEqual(device.requests,1)
                if device.requests:self.assertEqual(device.closed,1)
                if bad in ('stale-gpu','missing-weston','missing-jsapi'):self.assertEqual(device.requests,0)


class AdmissionCleanupTests(unittest.TestCase):
    def options(self,**changes):
        return SimpleNamespace(**dict(dict(serial='MEA2300009007113',device_profile='y02',
            gpu_actions=True,native_stock_gpu=True,gpu_process_loss_actions=True,
            fixture_directory=Path('/fixture'),stock_gpu_owner=None,retained_gpu_ownership=None,
            remote_media_host=None,media_actions=False,hevc_mse_actions=False,
            native_stock_power_rounds=0,native_stock_home_rounds=0,native_stock_passive_power=False),**changes))

    def package(self):
        return dict(appid=trial.APP,gpu_mode='auto',distribution_variant='gpu-private',
            touch_trial=True,diagnostics=True,diagnostic_capture=True,test_url=START,
            diagnostic_timeout_seconds=600,gpu_startup_override='')

    def test_actual_scope_and_package_admission(self):
        self.assertEqual(trial.native_stock_scope(self.options()),'process-loss')
        self.assertEqual(trial.native_stock_scope(self.options(serial='MEB0400008900794',
            device_profile='x7-landscape')),'process-loss')
        self.assertEqual(trial.native_stock_scope(self.options(gpu_process_loss_actions=False)),'rotation')
        for change in ({'serial':'7G12000010905426','device_profile':'y07'},
                {'serial':'MEB0400008900794','device_profile':'y02'},
                {'gpu_actions':False},{'native_stock_gpu':False},{'media_actions':True},
                {'hevc_mse_actions':True},{'native_stock_power_rounds':1},{'native_stock_home_rounds':1},
                {'native_stock_passive_power':True},{'fixture_directory':None},
                {'retained_gpu_ownership':Path('/old')},{'stock_gpu_owner':Path('/old')}):
            with self.subTest(change=change),self.assertRaises(AssertionError):
                trial.native_stock_scope(self.options(**change))
        trial.validate_native_stock_loss_package(self.package())
        for key,value in (('gpu_mode','off'),('test_url',URL),('diagnostic_timeout_seconds',False),
                ('diagnostic_timeout_seconds',0),('gpu_startup_override','required'),
                ('diagnostics',False),('diagnostic_capture',False),
                ('distribution_variant','cpu-clean')):
            with self.subTest(key=key),self.assertRaises(AssertionError):
                trial.validate_native_stock_loss_package(dict(self.package(),**{key:value}))

    def test_actual_cli_rejects_y07_and_missing_native_admission_without_device_io(self):
        common=['trial','--serial','7G12000010905426','--device-profile','y07','--gpu-actions',
            '--gpu-process-loss-actions','--archive','/not-an-archive','--output','/unused',
            '--fixture-directory','/fixture']
        for extra in ([],['--native-stock-gpu']):
            with patch.object(sys,'argv',common+extra), \
                    patch.object(trial.subprocess,'check_output',side_effect=AssertionError('Device IO forbidden')) as device:
                with self.assertRaisesRegex(AssertionError,'Process loss|Native stock GPU trial requires'):
                    trial.main()
                device.assert_not_called()

    def test_actual_runner_revalidates_architecture_all_data_roots_and_registry(self):
        roots=(trial.PKG,trial.PKG.replace('/secondary/','/'),'/userdata/miniapp/data/mini_app/pkg/'+trial.APP)
        for bad in ('armv7l',*roots,'registered'):
            with self.subTest(bad=bad),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);archive=root/'test.amr';archive.write_bytes(b'test archive')
                receipt=dict(self.package(),archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
                (root/'package-receipt.json').write_text(json.dumps(receipt))
                seal_launch_fixture(archive,receipt)
                calls=[]
                def read(command,execute):
                    calls.append(command)
                    if command=='uname -m':return 'armv7l' if bad=='armv7l' else 'aarch64'
                    if command=='hostname':return 'YoudaoDictionaryPen-113'
                    if command.startswith('pidof '):return ''
                    if command.startswith('test -e '):return 'occupied' if command.split()[2]==bad else 'free'
                    if command=='cat /etc/miniapp/resources/cfg.json':
                        return json.dumps(dict(device={'tp':'/dev/input/by-path/test'},screen=dict(
                            width=936,height=280,direction=270,tp_direction=270,tp_xoffset=0,tp_yoffset=0)))
                    if command=='cat /etc/miniapp/resources/local_packages.json':
                        return json.dumps({'PackageList':[{'id':trial.APP}]})
                    raise AssertionError('Unexpected preflight IO: '+command)
                argv=['trial','--serial','MEA2300009007113','--device-profile','y02',
                    '--gpu-actions','--native-stock-gpu','--gpu-process-loss-actions',
                    '--archive',str(archive),'--output',str(root/'output'),'--fixture-directory','/fixture']
                with patch.object(sys,'argv',argv),patch.object(trial,'checked_shell',side_effect=read), \
                        patch.object(trial,'verify_repaint_archive',return_value=None), \
                        patch.object(trial,'verify_tile_raster_archive',return_value=None), \
                        patch.object(trial.subprocess,'check_output',side_effect=AssertionError('No device calls')) as device:
                    with self.assertRaises(AssertionError) as error:trial.main()
                    if bad=='registered':self.assertIn('already registered',str(error.exception))
                    elif bad!='armv7l':self.assertIn('unoccupied app/data path',str(error.exception))
                    device.assert_not_called()
                if bad=='registered':self.assertEqual(sum(command.startswith('test -e ') for command in calls),3)

    def test_real_terminal_guard_and_orderly_home_are_required(self):
        identity=dict(boot='boot',session=SESSION,generation='1',pid='50',birth='90')
        terminal=dict(identity,phase='complete',uncertain='0',operation='-1',module0='hash',module1='hash',module2='hash')
        baseline=dict(boot='boot',taint='4096',modules='',node='',platform='',override='',dt='disabled',rail='4')
        log='browser database barrier and storage callbacks completed\nPen exit receipt: '+json.dumps(
            dict(session=SESSION,reason='host_stop',code=143,shutdown='orderly'))+'\n'
        for bad in (None,'stale-ack','stale-session','retained','missing-home','fallback','rail','unverified'):
            with self.subTest(bad=bad):
                guard=NativeStockGpuGuard.__new__(NativeStockGpuGuard)
                guard.before=baseline;guard.work='/work';guard.receipt={'active':[{}]}
                guard.kernel='old';guard.shell=lambda command:'old'
                state=dict(terminal)
                if bad=='stale-session':state['session']='b'*32
                if bad=='retained':state['phase']='ready'
                after=dict(baseline,rail='5') if bad=='rail' else dict(baseline)
                evidence={'native_gpu_loss':dict(verified=bad!='unverified',crash_requests=1,
                    native_owner_preserved=True,native_owner_identity=identity)}
                text='' if bad=='missing-home' else log+'retrying CPU once' if bad=='fallback' else log
                def private(name):
                    if name=='browser-session':return state['session']
                    self.assertEqual(name,'gpu-owner-exit')
                    return '\n'.join((state['session'],state['generation'],state['pid'],
                        'retained' if bad=='stale-ack' else 'released'))
                with patch.object(guard,'journal',return_value=state),patch.object(guard,'private',side_effect=private), \
                        patch.object(guard,'snapshot',return_value=after):
                    if bad:
                        with self.assertRaises(AssertionError):
                            trial.verify_native_stock_loss_cleanup(lambda command:text,'/work',SESSION,guard,evidence)
                        self.assertNotIn('cleanup_verified',evidence['native_gpu_loss'])
                    else:
                        trial.verify_native_stock_loss_cleanup(lambda command:text,'/work',SESSION,guard,evidence)
                        self.assertTrue(evidence['native_gpu_loss']['cleanup_verified'])
                        self.assertTrue(guard.verify_after()['owner_returned'])


if __name__=='__main__':unittest.main()
