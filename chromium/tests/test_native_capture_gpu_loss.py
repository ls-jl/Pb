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
"""Execute the actual fault collector with mocked CDP/proc boundaries, no device."""
import ast
import copy
import itertools
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
import native_capture_gpu_loss as probe


class CaptureGpuLossTests(unittest.TestCase):
    def state(self):
        return dict(phase='live',error='',guardFired=False,sourceEnded=False,trusted=True,liveTracks=2,
            configuration=dict(gpuLossTrial=True),connection='connected',remoteConnection='connected',
            outbound=dict(codec='video/H264',encoder='PenMppVideoEncoder',powerEfficient=True,frames=20,bytes=1000),
            inbound=dict(codec='video/H264',decoder='ExternalDecoder (PenMppVideoDecoder)',frames=18,bytes=900),
            decodedFrames=18,decodedAudioFrames=48000,audioInbound=dict(packets=100),sent=8,received=8,echoed=8,
            rtcIdentity=dict(document='12345678-1234-1234-1234-123456789abc',pairs=1,offers=1,
                sourceTracks=[dict(id='a',kind='audio'),dict(id='v',kind='video')],
                remoteTracks=[dict(id='ra',kind='audio'),dict(id='rv',kind='video')]))

    def advanced(self):
        value=self.state();value['outbound'].update(frames=40,bytes=3000);value['inbound'].update(frames=35,bytes=2800)
        value.update(decodedFrames=35,decodedAudioFrames=96000,sent=9,received=9,echoed=9)
        value['audioInbound']['packets']=200
        return value

    def test_real_continuity_validator_rejects_fallback_rebuild_stall_and_stale_data(self):
        probe.validate_capture_progress(self.state(),self.advanced())
        for fault in ('encoder','decoder','power','source','offers','document','tracks','video','bytes','audio','echo','guard','ended','untrusted'):
            value=self.advanced()
            if fault=='encoder':value['outbound']['encoder']='OpenH264'
            elif fault=='decoder':value['inbound']['decoder']='FFmpeg'
            elif fault=='power':value['outbound']['powerEfficient']=False
            elif fault=='source':value['liveTracks']=1
            elif fault=='offers':value['rtcIdentity']['offers']=2
            elif fault=='document':value['rtcIdentity']['document']='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
            elif fault=='tracks':value['rtcIdentity']['sourceTracks'][0]['id']='replacement'
            elif fault=='video':value['decodedFrames']=18
            elif fault=='bytes':value['outbound']['bytes']=1000
            elif fault=='audio':value['decodedAudioFrames']=48000
            elif fault=='echo':value['echoed']=8
            elif fault=='guard':value['guardFired']=True
            elif fault=='ended':value['sourceEnded']=True
            else:value['trusted']=False
            with self.subTest(fault=fault),self.assertRaises(AssertionError):probe.validate_capture_progress(self.state(),value)

    def scope(self,pid=43):
        return dict(scope='scoped',processes=[dict(pid=number,birth=str(birth),role=role,
            mali_maps=['/owned/mali.so'] if role in ('gpu','weston') else [])
            for number,birth,role in ((42,88,'browser'),(pid,99 if pid==43 else 100,'gpu'),
                (45,101,'renderer'),(46,102,'weston'))])

    def boundary(self):
        self.calls=[];self.runtime='/userdisk/owned/runtime';self.work='/userdisk/owned/work';self.session='a'*32
        self.owner=dict(pid='41',starttime='77',pgid='41')
        def shell(command):
            self.calls.append(command)
            if command=='cat '+self.work+'/browser-session':return self.session
            if command=='cat '+self.work+'/gpu-profile':return 'gpu'
            for pid,birth in ((41,77),(42,88),(43,99),(44,100)):
                if command=='readlink /proc/'+str(pid)+'/exe':return self.runtime+('/browser-supervisor' if pid==41 else '/pen_browser')
                if command=='cat /proc/'+str(pid)+'/stat':
                    fields=['S']+['0']*19;fields[19]=str(birth);fields[1]='41' if pid==42 else '42'
                    fields[2]='41' if pid==41 else '42'
                    return str(pid)+' (pen) '+' '.join(fields)
                if command=="tr '\\000' ' ' < /proc/"+str(pid)+'/cmdline':
                    return self.runtime+'/pen_browser '+('--pen-session='+self.session+' --pen-control-generation=1' if pid==42 else '--type=gpu-process')
                if command=="awk '{print $4}' /proc/"+str(pid)+'/stat':return '42'
                if command=='cat /proc/'+str(pid)+'/limits':return 'Max core file size        0       0       bytes\n'
            if command=='cat '+self.work+'/chromium.log':return '\n'.join('[44:1:date] '+message for message in (
                'PenMppVideoEncoder ready codec=H264','PenMppVideoEncoder output frames=1',
                'PenMppVideoDecoder initialized codec=H264'))
            self.fail('Unexpected device boundary: '+command)
        return shell

    def test_actual_owner_guard_refuses_foreign_and_reused_process_before_crashing(self):
        shell=self.boundary()
        self.assertEqual(probe.verify_fault_owner(shell,self.runtime,self.work,self.session,self.owner,self.scope())[1]['pid'],43)
        self.assertEqual(probe.verify_fault_owner(lambda c:shell(c)+'\n',self.runtime,self.work,self.session,
            self.owner,self.scope())[1]['pid'],43)
        for fault in ('birth','owner','session','scope','duplicate','group'):
            value=self.scope();owner=dict(self.owner);session=self.session
            if fault=='birth':value['processes'][1]['birth']='100'
            elif fault=='owner':owner['starttime']='0'
            elif fault=='session':session='b'*32
            elif fault=='scope':value['processes'][0]['mali_maps']=['/foreign/mali']
            elif fault=='group':owner['pgid']='99'
            else:value['processes'].append(dict(value['processes'][1]))
            with self.subTest(fault=fault),self.assertRaises((AssertionError,ValueError)):
                probe.verify_fault_owner(shell,self.runtime,self.work,session,owner,value)
        self.assertFalse(any('kill ' in command or 'insmod' in command for command in self.calls))

    def test_actual_fault_driver_issues_once_and_requires_new_gpu_and_same_transport(self):
        for fault in ('none','newline','delayed-epoch','same-gpu','software','renderer-epoch','bad-owner','cached-statistics'):
            shell=self.boundary();client=Mock();client.call.return_value={'result':{'value':9}}
            if fault=='newline':
                transport=shell;shell=lambda command:transport(command)+'\n'
            browser=Mock();result={};after=self.advanced()
            scope=Mock(side_effect=[self.scope(),self.scope(43 if fault=='same-gpu' else 44)])
            observations=itertools.count()
            def observed(*_):
                ordinal=next(observations)
                delayed=fault=='delayed-epoch' and ordinal<3
                if delayed:self.assertEqual(scope.call_count,1,'Queried replacement scope before a new presentation')
                return dict(presentation_epoch=1 if ordinal==0 or fault=='renderer-epoch' or delayed else 2)
            if fault=='software':after['outbound']['encoder']='OpenH264'
            if fault=='bad-owner':self.owner['starttime']='0'
            fresh=self.state()
            if fault=='cached-statistics':
                fresh=copy.deepcopy(after);fresh.update(sent=8,received=8,echoed=8)
            reads=itertools.chain([fresh],itertools.repeat(after));ticks=itertools.count()
            memory=dict(pss_kb=300000,swap_pss_kb=0,system=dict(MemAvailable=300000))
            with patch.object(probe,'Client',return_value=browser),patch.object(probe,'get_json',return_value={'webSocketDebuggerUrl':'owned'}),\
                    patch.object(probe,'device_fd_present',return_value=True),patch.object(probe,'sample_media_memory',return_value=memory),\
                    patch.object(probe,'observe_renderer',side_effect=observed):
                action=lambda:probe.run_capture_gpu_loss('owned',client,lambda:next(reads),self.state(),shell,self.work,
                    self.runtime,self.session,self.owner,scope,result,clock=lambda:next(ticks),sleep=lambda _:None)
                if fault in ('none','newline','delayed-epoch'):action();self.assertTrue(result['gpu_loss']['verified'])
                else:
                    with self.subTest(fault=fault),self.assertRaises(AssertionError):action()
                    self.assertFalse(result['gpu_loss']['verified'])
            self.assertEqual(browser.call.call_count,0 if fault=='bad-owner' else 1)
            if browser.call.call_count:browser.call.assert_called_once_with('Browser.crashGpuProcess')

    def test_real_actor_preflight_refuses_other_devices_backends_and_overlapping_soak(self):
        path=Path(__file__).with_name('miniapp_session_trial.py');tree=ast.parse(path.read_text())
        rule=next(n for n in tree.body if isinstance(n,ast.Assert) and isinstance(n.msg,ast.Constant)
            and 'Capture GPU loss requires isolated' in str(n.msg.value))
        base=dict(capture_rtc_gpu_loss_actions=True,capture_encode_actions=True,capture_hw_encoder_actions=True,
            capture_gpu_actions=True,capture_device_profile='y07',capture_source='system',serial='7G12000010905426',
            capture_rtc_soak_seconds=0,capture_native_tests_dir=None,capture_host_diagnostics=False)
        code=compile(ast.Module(body=[rule],type_ignores=[]),str(path),'exec')
        exec(code,dict(args=SimpleNamespace(**base)))
        for changes in ({'serial':'MEB0400008900794'},{'serial':'phone'},{'capture_source':'diagnostic'},
                {'capture_gpu_actions':False},{'capture_hw_encoder_actions':False},{'capture_encode_actions':False},
                {'capture_device_profile':'meb'},{'capture_rtc_soak_seconds':60},{'capture_native_tests_dir':'foreign'},
                {'capture_host_diagnostics':True}):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):
                exec(code,dict(args=SimpleNamespace(**dict(base,**changes))))

    def test_actual_fixture_is_explicit_bounded_and_rejects_other_modes(self):
        source=Path(__file__).with_name('fixtures')/'capture-encode.js'
        script=r'''
const fs=require('fs'),vm=require('vm');
function configure(...args){
  const start={onclick:null};let timeout=0;
  const context={document:{querySelector:()=>start},window:{},addEventListener:()=>{},
    setTimeout:(_,delay)=>{timeout=delay;return 1;},
    navigator:{mediaDevices:{getUserMedia:()=>new Promise(()=>{})}},
    RTCRtpSender:{getCapabilities:()=>({codecs:[{mimeType:'video/H264'}]})},RTCPeerConnection:function(){}};
  vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),context);
  const accepted=context.window.configureCaptureEncoding(...args);
  if(accepted){
    start.onclick({isTrusted:true});
    const expected=args[6]?60000:args[5]?90000:20000;
    if(timeout!==expected)throw Error('wrong fixture deadline');
  }
  return accepted;
}
if(!configure('rtc','h264',960,720,'automatic',0,true))throw Error('fault refused');
if(!configure('rtc','h264',960,720,'automatic',60,false))throw Error('soak regressed');
for(const args of [['record','h264',960,720,'automatic',0,true],['rtc','vp8',960,720,'automatic',0,true],
 ['rtc','h264',960,720,'automatic',60,true],['rtc','h264',960,720,'automatic',0,'true']]){
 if(configure(...args))throw Error('unsupported fault admitted');
}
'''
        subprocess.run(['node','-e',script,str(source)],check=True,timeout=10)


if __name__=='__main__':unittest.main()
