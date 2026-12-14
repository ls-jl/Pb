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
import copy
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from native_webcodecs_controls import validate_native,validate_result,PHASES


def result(mode):
    phases=[]
    for index,(width,height,bitrate) in enumerate(PHASES):
        pixels=[]
        for offset in range(6):
            ordinal=index*6+offset;reference=(32+ordinal*6-16)*255/219
            pixels.append(dict(index=ordinal,timestamp=ordinal*33333-10000,width=width,height=height,
                format='BGRX',observed=[reference]*3,expected=reference))
        phases.append(dict(index=index,width=width,height=height,bitrate=bitrate,encoded=6,decoded=6,pixels=pixels,
            support=dict(supported=True,config=dict(codec='avc1.42001f',width=width,height=height,bitrate=bitrate,
                bitrateMode=mode,hardwareAcceleration='prefer-hardware',latencyMode='realtime',avc=dict(format='annexb')))))
    return dict(kind='pen-webcodecs-controls-v1',id=1,mode=mode,completed=True,finished=True,running=False,error='',
        awaitingAdvance=False,bytes=1024,phases=phases)


class WebCodecsControls(unittest.TestCase):
    def test_actual_controller_guard_and_dispatch_preserve_ordinary_media(self):
        source=Path(__file__).with_name('miniapp_rotation_trial.py')
        main=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='main')
        guard=next(n for n in main.body if isinstance(n,ast.Assert) and isinstance(n.test,ast.BoolOp) and
            ast.unparse(n.test).startswith('not args.webcodecs_controls'))
        fields={n.attr for n in ast.walk(guard) if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='args'}
        good={name:False for name in fields}
        good.update(webcodecs_controls=True,device_profile='y07',gpu_actions=True,media_actions=True,
            media_native_only=True,fixture_directory='/owned-fixtures')
        code=compile(ast.Module(body=[guard],type_ignores=[]),str(source),'exec')
        for subset in (False,True):exec(code,{'args':SimpleNamespace(**{**good,'media_native_only':subset})})
        for key in fields-{'webcodecs_controls'}:
            bad={**good,key:False if good[key] else True}
            if key=='device_profile':bad[key]='x7-landscape'
            with self.assertRaises(AssertionError):exec(code,{'args':SimpleNamespace(**bad)})
        check=next(n for n in main.body if isinstance(n,ast.FunctionDef) and n.name=='check')
        dispatch=next(n for n in check.body if isinstance(n,ast.If) and ast.unparse(n.test)=='args.webcodecs_controls')
        for selected in (False,True):
            controls=Mock();ordinary=Mock()
            args=SimpleNamespace(webcodecs_controls=selected,display_power_actions=False,input_resync_actions=False,host_scene_actions=False,media_actions=True,gpu_actions=True,serial='owned',
                output='output',fixture_directory='fixtures',y07_volume_actions=False,remote_send_actions=False,
                media_home_actions=False)
            values=dict(args=args,receipt={'test_url':'owned-url'},shell='shell',RUNTIME='runtime',WORK='work',
                current='current',row={},remote='/userdisk/pen-owned',inject='inject',capture='capture',
                fd_probe=True,remote_sender=None,y07_volume_trial=None)
            with patch('native_webcodecs_controls.run_checks',controls),patch('native_rotated_media_checks.run_rotated_media_checks',ordinary):
                exec(compile(ast.Module(body=[dispatch],type_ignores=[]),str(source),'exec'),values)
            self.assertEqual(controls.call_count,int(selected));self.assertEqual(ordinary.call_count,int(not selected))
            if not selected:self.assertIsNone(ordinary.call_args.kwargs['active_home'])
        outcome=next(n for n in ast.walk(main) if isinstance(n,ast.If) and ast.unparse(n.test)=='args.webcodecs_controls' and
            any(isinstance(node,ast.Assign) and any(isinstance(target,ast.Subscript) and
                isinstance(target.slice,ast.Constant) and target.slice.value=='outcome' for target in node.targets) for node in n.body))
        for subset in (False,True):
            values={'args':SimpleNamespace(webcodecs_controls=True,media_native_only=subset),'evidence':{}}
            exec(compile(ast.Module(body=[outcome],type_ignores=[]),str(source),'exec'),values)
            self.assertEqual(values['evidence']['outcome'],'verified-'+('native' if subset else 'four-direction')+'-webcodecs-controls-gpu')

    def test_result_requires_every_phase_actual_size_mode_timestamp_and_pixel(self):
        for mode in ('constant','variable'):
            good=result(mode);self.assertEqual(validate_result(good,mode)['encoded'],24)
            for mutate in (lambda v:v.update(completed=False),lambda v:v.update(bytes=True),
                lambda v:v['phases'][1].update(encoded=5),lambda v:v['phases'][2].update(width=640),
                lambda v:v['phases'][0]['support']['config'].update(bitrateMode='wrong'),
                lambda v:v['phases'][3]['pixels'][0].update(timestamp=0),
                lambda v:v['phases'][3]['pixels'][0].update(index=True),
                lambda v:v['phases'][1]['pixels'][0].update(format='unknown'),
                lambda v:v['phases'][2]['pixels'][0].update(observed=[float('nan')]*3)):
                bad=copy.deepcopy(good);mutate(bad)
                with self.assertRaises(AssertionError):validate_result(bad,mode)

    def test_native_progress_not_preference_flag_proves_the_native_path(self):
        good='PenMppVideoEncoder ready codec=H264\nPenMppVideoEncoder destroyed frames=24\n'
        for thread in range(10,14):
            prefix=f'[123:{thread}:date:WARNING:file:10] PenMppVideoDecoder '
            initialize=prefix+'initialized codec=H264 format=NV12 consumer_limit=4 dpb_limit=24 low_delay=1 output=dmabuf cacheable_requested=0\n'
            good+=initialize+prefix+'flushed frames=6\n'+initialize
        self.assertEqual(validate_native(good)['native_decoded'],24)
        self.assertEqual(validate_native(good)['post_flush_reinitializations'],4)
        for bad in ('',good.replace('frames=24','frames=1'),good.replace('flushed frames=6','flushed frames=0'),
            good+'PenMppVideoEncoder failed stage=rate-config',good+'InitFallbackEncoder',
            good+'rejected rate update',good+'PenMppVideoEncoder destroyed frames=1',
            good.replace('low_delay=1','low_delay=0'),good.replace('output=dmabuf','output=shm'),
            good.replace('[123:10:date:WARNING:file:10] PenMppVideoDecoder flushed','[123:99:date:WARNING:file:10] PenMppVideoDecoder flushed'),
            good.replace('flushed frames=6\n','flushed frames=6\n'+initialize,1)):
            with self.assertRaises(AssertionError):validate_native(bad)


if __name__=='__main__':unittest.main()
