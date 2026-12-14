#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Check the diagnostic coordinate oracle independently of device sessions."""
import unittest
import ast
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import hashlib
import sys
import zipfile
from unittest.mock import Mock, patch
from miniapp_rotation_trial import raw_point, scanout_point, capture_response, acquire_capture, CaptureLeaseBusy, rotation_profile, record_failure_capture
from native_rotated_chrome_checks import chrome_points,validate_panel_header_seam,validate_theme_borders
from native_tab_departure_checks import tab_controls,departure_url
from native_overflow_checks import interrupted_begins,run_overflow_checks
import miniapp_rotation_trial
from launch_archive_fixture import seal_launch_fixture

class CaptureToolTests(unittest.TestCase):
    def test_explicit_tool_is_bound_to_the_packaged_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);tool=root/'capture';tool.write_bytes(b'fixture ELF')
            digest=hashlib.sha256(tool.read_bytes()).hexdigest()
            raw=json.dumps(dict(platform=dict(build=dict(capture_sha256=digest)))).encode()
            archive=root/'test.amr'
            with zipfile.ZipFile(archive,'w') as package:
                package.writestr('assets/browser-runtime/runtime-manifest.json',raw)
            receipt=dict(runtime_manifest_sha256=hashlib.sha256(raw).hexdigest())
            self.assertEqual(miniapp_rotation_trial.verify_capture_tool(archive,receipt,tool)['sha256'],digest)
            tool.write_bytes(b'other ELF')
            with self.assertRaisesRegex(AssertionError,'does not match'):
                miniapp_rotation_trial.verify_capture_tool(archive,receipt,tool)
            with self.assertRaisesRegex(AssertionError,'Unbound runtime'):
                miniapp_rotation_trial.verify_capture_tool(archive,dict(runtime_manifest_sha256='0'*64),tool)
            link=root/'link';link.symlink_to(tool)
            with self.assertRaisesRegex(AssertionError,'regular ELF'):
                miniapp_rotation_trial.verify_capture_tool(archive,receipt,link)


class WebGLObserverTests(unittest.TestCase):
    def test_actual_observer_distinguishes_progress_and_a_stopped_counter(self):
        for end,advanced in ((31,True),(30,False),(20,False)):
            states=[dict(gpu=dict(verified=True,frames=n,renderer='ANGLE Mali-G52')) for n in (20,end)]
            with patch.object(miniapp_rotation_trial.time,'sleep') as wait:
                result=miniapp_rotation_trial.observe_webgl_progress(Mock(side_effect=states))
            wait.assert_called_once_with(1)
            self.assertEqual(result['advanced'],advanced)
            self.assertEqual(result['before']['frames'],20);self.assertEqual(result['after']['frames'],end)

    def test_invalid_gpu_identity_or_reversed_counter_is_not_zero_progress(self):
        original=dict(verified=True,frames=20,renderer='ANGLE Mali-G52')
        for change in (dict(frames=19),dict(frames=True),dict(frames='21'),
                dict(verified=False),dict(renderer='softpipe')):
            with self.subTest(change=change),patch.object(miniapp_rotation_trial.time,'sleep'),self.assertRaises(AssertionError):
                miniapp_rotation_trial.observe_webgl_progress(Mock(side_effect=[dict(gpu=original),dict(gpu={**original,**change})]))
from remote_shell_fixture import legacy_transport, RemoteResult

class GeometryTest(unittest.TestCase):
    def test_hevc_mse_rotation_requires_an_explicit_isolated_renderer_workload(self):
        cases=([],['--gpu-actions'],
            ['--gpu-actions','--fixture-directory','unused','--media-actions'],
            ['--gpu-actions','--fixture-directory','unused','--performance-actions'])
        for extra in cases:
            argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--hevc-mse-actions',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'HEVC rotation requires'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_hevc_accepts_cpu_or_gpu_intent_but_still_reaches_package_preflight_before_adb(self):
        for renderer in ([],['--gpu-actions']):
            argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused',
                  '--hevc-mse-actions','--fixture-directory','unused',*renderer]
            with self.subTest(renderer=renderer),patch.object(sys,'argv',argv), \
                    patch.object(Path,'read_text',side_effect=RuntimeError('package preflight reached')), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(RuntimeError,'package preflight reached'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_actual_trace_callback_retains_post_window_raw_before_parsing(self):
        from types import SimpleNamespace
        source=Path(miniapp_rotation_trial.__file__)
        main=next(node for node in ast.parse(source.read_text()).body if isinstance(node,ast.FunctionDef) and node.name=='main')
        function=next(node for node in main.body if isinstance(node,ast.FunctionDef) and node.name=='frame_trace')
        session='b'*32
        meta=dict(version=1,started_ns=8,stopped_ns=9,count=0,dropped=0,clock_errors=0,idle_skips=1)
        for invalid in (False,True):
            with self.subTest(invalid=invalid),tempfile.TemporaryDirectory() as directory:
                log='[clock] Pen gate trace meta: '+json.dumps({**meta,'dropped':int(invalid)})+'\n'
                def shell(command):
                    if command=='cat /owned/capture-endpoint':return '/run/pen-browser-'+session+'-fixture/capture.sock'
                    if command.startswith('LD_LIBRARY_PATH='):return json.dumps(dict(started_ns=8,stopped_ns=9))+'\nTRACE_STATUS:0'
                    self.assertEqual(command,'cat /owned/weston.log');return log
                namespace=dict(vars(miniapp_rotation_trial),args=SimpleNamespace(output=Path(directory)),
                    current={'session':session},WORK='/owned',RUNTIME='/runtime',remote='/remote',shell=shell,q=miniapp_rotation_trial.shlex.quote)
                exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),namespace)
                if invalid:
                    with self.assertRaisesRegex(AssertionError,'Incomplete or invalid'):namespace['frame_trace']('read')
                else:
                    trace=namespace['frame_trace']('read');self.assertEqual(trace['input_gate_trace']['count'],0)
                    binding=trace['raw_gate_log'];self.assertEqual(binding['session'],session)
                    self.assertEqual(binding['bytes'],len(log.encode()))
                    self.assertEqual(binding['sha256'],hashlib.sha256(log.encode()).hexdigest())
                paths=list(Path(directory).glob('frame-trace-*.log'));self.assertEqual(len(paths),1)
                self.assertEqual(paths[0].read_bytes(),log.encode());self.assertEqual(paths[0].stat().st_mode&0o777,0o600)
                with self.assertRaises(FileExistsError):namespace['frame_trace']('read')

    def test_optional_crash_counter_keeps_absence_distinct_and_rejects_bad_reads(self):
        from remote_shell import checked_shell
        def shell(command):
            return checked_shell(command, lambda wrapped: subprocess.check_output(
                ['sh','-c',wrapped], text=True, stderr=subprocess.STDOUT, timeout=5))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"counter 'quoted'"
            absent=miniapp_rotation_trial.read_crash_counter(shell,str(path))
            self.assertEqual(absent,dict(present=False,count=None))
            path.write_text('0\n')
            zero=miniapp_rotation_trial.read_crash_counter(shell,str(path))
            self.assertEqual(zero,dict(present=True,count=0));self.assertNotEqual(zero,absent)
            path.write_text('3\n')
            self.assertEqual(miniapp_rotation_trial.read_crash_counter(shell,str(path)),dict(present=True,count=3))
            for raw in ('','-1','invalid','0\n0'):
                path.write_text(raw)
                with self.subTest(raw=raw), self.assertRaises(AssertionError):
                    miniapp_rotation_trial.read_crash_counter(shell,str(path))
            path.unlink();path.symlink_to(Path(directory)/'missing')
            with self.assertRaises(subprocess.CalledProcessError):
                miniapp_rotation_trial.read_crash_counter(shell,str(path))
            with self.assertRaises(subprocess.CalledProcessError):
                miniapp_rotation_trial.read_crash_counter(shell,directory)
        def denied(command):raise subprocess.CalledProcessError(1,['redacted'])
        with self.assertRaises(subprocess.CalledProcessError):
            miniapp_rotation_trial.read_crash_counter(denied)

    def test_actual_non_chrome_startup_waits_for_effective_scene_admission(self):
        from types import SimpleNamespace
        source=Path(miniapp_rotation_trial.__file__)
        main=next(node for node in ast.parse(source.read_text()).body if isinstance(node,ast.FunctionDef) and node.name=='main')
        function=next(node for node in main.body if isinstance(node,ast.FunctionDef) and node.name=='wait_ready')
        reads=[];queries=[];session='b'*32
        geometry='panel=568x1210 rotation=180 crop=0..568,0..1210\n'
        clear='Pen diagnostic touch gate: enabled reason=clear\n'
        logs=[geometry+clear+'Pen diagnostic touch gate: blocked reason=upper-plane\n',geometry+clear]
        def shell(command):
            values={'pidof miniapp':'42',"awk '{print $22}' /proc/42/stat":'100',
                'cat /owned/data/browser-session 2>/dev/null || true':session,
                'cat /owned/data/browser-ready 2>/dev/null || true':session,
                'cat /owned/data/input-enabled 2>/dev/null || true':'1',
                'readlink /proc/55/exe':'/owned/runtime/browser-supervisor'}
            if command=='cat /owned/data/weston.log':
                reads.append(command);return logs[min(len(reads)-1,1)]
            self.assertIn(command,values);return values[command]
        def page():
            queries.append(len(reads))
            return dict(width=568,height=1130,url='http://fixture/rotation-seat.html',result={'trusted':True})
        namespace=dict(vars(miniapp_rotation_trial),args=SimpleNamespace(startup_observations=False,chrome_actions=False,capture_frame_actions=False),
            miniapp='42',birth='100',WORK='/owned/data',RUNTIME='/owned/runtime',shell=shell,q=miniapp_rotation_trial.shlex.quote,
            identity=lambda:{'pid':'55'},expected={'native':(568,1210,180)},current={},
            read_page=page,receipt={'test_url':'http://fixture/rotation-seat.html'},evidence={})
        exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),namespace)
        with patch('miniapp_rotation_trial.time.sleep'),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            namespace['wait_ready']('native')
            adb.assert_not_called()
        self.assertEqual(len(reads),2)
        self.assertEqual(queries,[2],'Permission plus an old clear must not admit the covered scene')
        self.assertTrue(namespace['current']['scene_gate_verified'])

    def test_startup_observations_refuse_wrong_or_combined_workloads_before_device_access(self):
        cases=([],['--gpu-actions','--fixture-directory','unused'],
            ['--device-profile','y07','--fixture-directory','unused'],
            ['--device-profile','y07','--gpu-actions','--fixture-directory','unused','--performance-actions'])
        for extra in cases:
            argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--startup-observations',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Startup observations require'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_performance_pipeline_is_inert_unless_explicitly_requested(self):
        from types import SimpleNamespace
        args=SimpleNamespace(performance_chromium_trace=False)
        with patch('cdp_client.get_json') as read,patch('cdp_client.Client') as client, \
                patch('pipeline_trace.PipelineTrace') as trace:
            self.assertIsNone(miniapp_rotation_trial.performance_pipeline(args,Mock(),Path('/unused')))
            read.assert_not_called();client.assert_not_called();trace.assert_not_called()

    def test_performance_pipeline_passes_only_requested_categories(self):
        from types import SimpleNamespace
        args=SimpleNamespace(performance_chromium_trace=True,performance_gpu_raster_trace=False,
            physical_scroll_trace=False,performance_wayland_trace=True,performance_task_trace=True,performance_main_frame_trace=True,
            performance_paint_trace=False,performance_paint_recording_trace=False,performance_paint_cache_trace=False,
            performance_shader_trace=False)
        native=Mock();path=Path('/unused')
        with patch('cdp_client.get_json',return_value={'webSocketDebuggerUrl':'ws://fixture'}) as read, \
                patch('cdp_client.Client') as client,patch('pipeline_trace.PipelineTrace') as trace:
            self.assertIs(miniapp_rotation_trial.performance_pipeline(args,native,path),trace.return_value)
            read.assert_called_once_with('http://127.0.0.1:19381/json/version')
            client.assert_called_once_with('ws://fixture')
            trace.assert_called_once_with(client.return_value,native,path,
                gpu_raster=False,input_scrolling=False,wayland=True,task_timing=True,main_frame=True,paint=False,paint_recording=False,paint_cache=False,shader_timing=False,paint_layer_window=False)
        args.performance_shader_trace=True;args.performance_gpu_raster_trace=True;args.performance_main_frame_trace=False
        with patch('cdp_client.get_json',return_value={'webSocketDebuggerUrl':'ws://fixture'}), \
                patch('cdp_client.Client') as client,patch('pipeline_trace.PipelineTrace') as trace:
            miniapp_rotation_trial.performance_pipeline(args,native,path)
            trace.assert_called_once_with(client.return_value,native,path,
                gpu_raster=True,input_scrolling=False,wayland=True,task_timing=True,main_frame=False,
                paint=False,paint_recording=False,paint_cache=False,shader_timing=True,paint_layer_window=False)

    def test_layer_window_requires_explicit_cache_companion_before_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--performance-paint-layer-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Paint layer window requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_shader_trace_requires_isolated_bounded_gpu_before_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused',
            '--device-profile','y07','--fixture-directory','unused','--performance-actions','--gpu-actions',
            '--performance-heavy','--performance-layout','native','--performance-rounds','1',
            '--performance-duration','10','--performance-sampling','edges','--performance-trace',
            '--performance-chromium-trace','--physical-scroll-trace','--performance-gpu-raster-trace',
            '--performance-task-trace','--performance-wayland-trace','--performance-shader-trace']
        for extra in ([],['--performance-shader-restart']):
            with patch.object(sys,'argv',argv+extra),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaises(FileNotFoundError):miniapp_rotation_trial.main()
                adb.assert_not_called()
        missing_shader=[v for v in argv if v!='--performance-shader-trace']+['--performance-shader-restart']
        with patch.object(sys,'argv',missing_shader),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Shader restart requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()
        invalid=[]
        for flag in ('--gpu-actions','--performance-task-trace','--performance-wayland-trace',
                '--performance-gpu-raster-trace','--performance-chromium-trace','--performance-trace',
                '--physical-scroll-trace','--performance-heavy'):
            case=list(argv);case.remove(flag);invalid.append(case)
        for old,new in (('y07','x7-landscape'),('10','20'),('native','both'),('edges','full')):
            case=list(argv);case[case.index(old)]=new;invalid.append(case)
        case=list(argv);case[case.index('--performance-rounds')+1]='3';invalid.append(case)
        for flag in ('--performance-main-frame-trace','--performance-paint-trace',
                '--performance-paint-recording-trace','--performance-paint-cache-trace',
                '--shader-cache-actions','--startup-observations','--chrome-actions','--media-actions'):
            invalid.append([*argv,flag])
        invalid.append([*argv,'--performance-stack-engine','unused'])
        for case in invalid:
            with self.subTest(argv=case),patch.object(sys,'argv',case), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Shader tracing requires'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_shader_restart_files_have_a_separate_namespace_and_never_overwrite_initial(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            a=miniapp_rotation_trial.performance_observation_directory(root,'native')
            b=miniapp_rotation_trial.performance_observation_directory(root,'native','warm-restart')
            self.assertEqual(a.name,'performance-native');self.assertEqual(b.name,'performance-native-warm-restart')
            self.assertNotEqual(a,b)
            for phase in ('initial','warm-restart'):
                with self.assertRaises(FileExistsError):miniapp_rotation_trial.performance_observation_directory(root,'native',phase)
            for mode,phase in (('rotate90','warm-restart'),('native','other'),('../outside','initial')):
                with self.assertRaises(AssertionError):miniapp_rotation_trial.performance_observation_directory(root,mode,phase)

    def test_native_lifecycle_capture_names_are_bounded_and_unique(self):
        from miniapp_rotation_trial import observation_label
        phases=['power-wake-'+str(i) for i in range(1,4)]+['home-restart-'+str(i) for i in range(1,11)]
        labels=[observation_label('native',phase) for phase in phases]
        self.assertEqual(len(set(labels)),13)
        for phase in phases:
            with self.assertRaises(AssertionError):observation_label('rotate90',phase)
        for phase in ('power-wake-0','power-wake-4','home-restart-0','home-restart-11','../power-wake-1'):
            with self.assertRaises(AssertionError):observation_label('native',phase)

    def test_cache_trace_requires_measured_gpu_recording_before_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--performance-paint-cache-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Cache search trace requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_fragment_trace_requires_the_short_layer_window_before_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--performance-paint-fragment-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Fragment tracing requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_fragment_archive_requires_its_exact_rebuilt_patch(self):
        name='0450-opt-in-fragment-paint-stage-trace.patch'
        sha=hashlib.sha256((miniapp_rotation_trial.PROJECT/'chromium/patches'/name).read_bytes()).hexdigest()
        source={'patches':[{'file':name,'sha256':sha}]}
        good={'engine':'pen_browser','source':source,'unstripped_content_sha256':'engine',
              'engine_build':{'kind':'completed_engine_build_v1','engine':'pen_browser',
                  'inputs':{'source_inputs':hashlib.sha256(json.dumps(source,indent=2).encode()).hexdigest()},
                  'outputs':{'pen_browser':'engine'}}}
        with tempfile.TemporaryDirectory() as root:
            archive=Path(root)/'test.amr'
            for changes in ({},{'source':{'patches':[]}},{'source':{'patches':source['patches']*2}},
                            {'unstripped_content_sha256':'old'}):
                raw=json.dumps({**good,**changes}).encode()
                with zipfile.ZipFile(archive,'w') as z:z.writestr('assets/browser-runtime/runtime-manifest.json',raw)
                metadata={'runtime_manifest_sha256':hashlib.sha256(raw).hexdigest()}
                if changes:
                    with self.assertRaises(AssertionError):miniapp_rotation_trial.verify_paint_cache_trace_archive(archive,metadata,name)
                else:self.assertEqual(miniapp_rotation_trial.verify_paint_cache_trace_archive(archive,metadata,name),sha)

    def test_cache_trace_archive_refuses_old_wrong_or_unbound_sources(self):
        name='0430-opt-in-paint-cache-search-trace.patch'
        sha=hashlib.sha256((miniapp_rotation_trial.PROJECT/'chromium/patches'/name).read_bytes()).hexdigest()
        good={'engine':'pen_browser','source':{'patches':[{'file':name,'sha256':sha}]},
            'engine_build':{'kind':'completed_engine_build_v1','engine':'pen_browser',
                'inputs':{'source_inputs':''},'outputs':{'pen_browser':'engine'}},'unstripped_content_sha256':'engine'}
        good['engine_build']['inputs']['source_inputs']=hashlib.sha256(json.dumps(good['source'],indent=2).encode()).hexdigest()
        with tempfile.TemporaryDirectory() as root:
            archive=Path(root)/'test.amr'
            for change in ({},{'source':{'patches':[]}},{'source':{'patches':[{'file':name,'sha256':'wrong'}]}},
                    {'source':{'patches':good['source']['patches']*2}},
                    {'engine':'content_shell'},{'unstripped_content_sha256':'old'},
                    {'engine_build':{**good['engine_build'],'kind':'unproven'}},
                    {'engine_build':{**good['engine_build'],'inputs':{'source_inputs':'old'}}}):
                raw=json.dumps({**good,**change}).encode()
                with zipfile.ZipFile(archive,'w') as z:z.writestr('assets/browser-runtime/runtime-manifest.json',raw)
                metadata={'runtime_manifest_sha256':hashlib.sha256(raw).hexdigest()}
                with self.subTest(change=change):
                    if not change:self.assertEqual(miniapp_rotation_trial.verify_paint_cache_trace_archive(archive,metadata),sha)
                    else:
                        with self.assertRaises(AssertionError):miniapp_rotation_trial.verify_paint_cache_trace_archive(archive,metadata)
                with self.assertRaises(AssertionError):miniapp_rotation_trial.verify_paint_cache_trace_archive(archive,{'runtime_manifest_sha256':'wrong'})

    def test_paint_recording_requires_owned_ten_second_physical_trace_before_device_access(self):
        for extra in ([],['--performance-paint-trace','--performance-main-frame-trace',
                '--performance-chromium-trace','--performance-trace','--performance-actions',
                '--performance-sampling','edges']):
            argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused',
                '--performance-paint-recording-trace',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Paint recording requires'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_paint_trace_requires_main_frame_correlation_before_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--performance-paint-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Paint tracing requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_main_frame_trace_requires_explicit_pipeline_before_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--performance-main-frame-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Main-frame tracing requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_task_trace_requires_explicit_pipeline_before_any_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--performance-task-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Task tracing requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_wayland_trace_requires_explicit_pipeline_before_any_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--performance-wayland-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Wayland tracing requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_y07_rotated_ime_requires_its_measured_separate_workload(self):
        for extra in ([],['--device-profile','y07','--fixture-directory','unused'],
                      ['--y07-ime-language-reference','unused']):
            argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--y07-ime-actions',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Y07 rotated IME requires'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_y07_rotated_ime_refuses_the_other_connected_sku_before_mutation(self):
        from test_ordinary_package_trial import write_preflight_archive
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            reference=root/'reference';reference.mkdir()
            (reference/'receipt.json').write_text(json.dumps(dict(restored=True,
                language_toggle_probe=dict(original_key_pixels_restored=True))))
            for name in ('owned-keyboard.png','language-toggle.png'):(reference/name).write_bytes(b'not rendered')
            receipt_path=root/'package-receipt.json';receipt=json.loads(receipt_path.read_text())
            receipt.update(diagnostics=True,diagnostic_capture=True,diagnostic_timeout_seconds=600,
                test_url='http://127.0.0.1:49153/rotation-seat.html?ime=1&latin=1&limit=32')
            receipt_path.write_text(json.dumps(receipt));calls=[]
            @legacy_transport
            def adb(command,**unused):
                self.assertEqual(command[:4],['adb','-s','other-sku','shell']);text=command[4];calls.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text.startswith('pidof '):return ''
                if text.endswith('echo free'):return 'free'
                if text.endswith('echo fresh'):return 'fresh'
                if text=='cat /etc/miniapp/resources/cfg.json':
                    return json.dumps(dict(screen=dict(width=960,height=266,direction=270,
                        tp_direction=270,tp_xoffset=113,tp_yoffset=0),device=dict(tp='/dev/input/by-path/hyn_ts')))
                self.fail('Unexpected device operation: '+text)
            argv=['trial','--serial','other-sku','--archive',str(archive),'--output',str(root/'out'),
                '--device-profile','y07','--fixture-directory',str(root),'--y07-ime-actions',
                '--y07-ime-language-reference',str(reference)]
            with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output',side_effect=adb), \
                    patch('miniapp_rotation_trial.subprocess.run') as run:
                with self.assertRaisesRegex(AssertionError,'Y07 trial requires'):miniapp_rotation_trial.main()
                run.assert_not_called()
            self.assertFalse(any(text.startswith(('miniapp_cli ','kill ','rm ','mkdir ')) for text in calls))

    def test_volume_scope_rejects_unmeasured_sku_or_missing_native_scope_before_adb(self):
        for extra in (['--media-actions','--media-native-only'],
                ['--device-profile','y07','--media-actions']):
            argv=['miniapp_rotation_trial.py','--serial','fixture','--archive','missing.amr',
                '--output','unused','--y07-volume-actions',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Y07 volume requires'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_overflow_actual_failure_path_never_requests_firmware_capture(self):
        evidence={};capture=Mock()
        current={'mode':'native','width':568,'height':1210,'toolbar':80,'rotation':180}
        with self.assertRaisesRegex(AssertionError,'No actual partial-snap'):
            run_overflow_checks(lambda:{'result':{}},Mock(),capture,lambda _: '',
                '/owned/work',current,Path('/unused'),evidence)
        self.assertEqual(capture.call_args_list,[unittest.mock.call('native-overflow-before'),
            unittest.mock.call('native-overflow-failed')])

    def test_overflow_actual_success_path_accepts_the_owned_capture_only_signature(self):
        from types import SimpleNamespace
        state={'clicks':[],'touches':0,'cancels':0,'last':None}
        log='Pen overflow begin page=1 offset=200.5 visible_x=-440 model_x=-440 interrupted=1\n'*6
        current={'mode':'native','width':568,'height':1210,'toolbar':80,'rotation':180}
        # Exercise control flow with a fake image boundary, not a pixel claim or
        # an undeclared Pillow dependency in the standard-library host suite.
        frame=Mock(size=(568,1210));frame.convert.return_value=frame
        frame.transpose.return_value=frame;frame.crop.return_value=frame
        image=SimpleNamespace(open=Mock(return_value=frame),
            Transpose=SimpleNamespace(ROTATE_90=90,ROTATE_180=180,ROTATE_270=270))
        difference=Mock();difference.getextrema.return_value=[(0,0)]*3
        pil=SimpleNamespace(Image=image,ImageChops=SimpleNamespace(difference=Mock(return_value=difference)))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);evidence={};capture=Mock()
            with patch.dict(sys.modules,{'PIL':pil}):
                run_overflow_checks(lambda:{'result':state},Mock(),capture,Mock(side_effect=['',log]),
                    '/owned/work',current,root,evidence)
            self.assertTrue(evidence['overflow_motion']['verified'])
            self.assertEqual(evidence['overflow_motion']['stopped_pixel_error'],0)
            self.assertEqual(capture.call_args_list,[unittest.mock.call('native-overflow-before'),
                unittest.mock.call('native-overflow-after')])

    def test_native_media_scope_requires_its_workload_before_any_device_access(self):
        argv=['miniapp_rotation_trial.py','--serial','fixture','--archive','missing.amr',
            '--output','unused','--media-native-only']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Native-only media requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_failure_diagnostic_uses_only_owned_capture_and_preserves_original_error(self):
        evidence={'outcome':'failed','error':'original page assertion'}
        capture=Mock(return_value={'released':True,'width':568,'height':1210})
        record_failure_capture(evidence,capture)
        capture.assert_called_once_with('failure-owned')
        self.assertEqual(evidence['error'],'original page assertion')
        self.assertEqual(evidence['failure_owned_capture_file'],'failure-owned.png')
        self.assertTrue(evidence['failure_owned_capture']['released'])
        self.assertNotIn('failure_upper_capture',evidence)

    def test_failure_diagnostic_does_not_mask_exit_or_fallback_to_firmware_capture(self):
        evidence={'outcome':'failed','error':'original page assertion'}
        capture=Mock(side_effect=RuntimeError('session already exited'))
        with patch('miniapp_rotation_trial.subprocess.check_output') as command:
            record_failure_capture(evidence,capture)
            command.assert_not_called()
        capture.assert_called_once_with('failure-owned')
        self.assertEqual(evidence['error'],'original page assertion')
        self.assertEqual(evidence['failure_owned_capture_error'],'session already exited')
        self.assertNotIn('failure_owned_capture_file',evidence)
        bounded={}
        with patch('miniapp_rotation_trial.subprocess.check_output') as command:
            record_failure_capture(bounded,Mock(side_effect=RuntimeError('x'*4096)))
            command.assert_not_called()
        self.assertEqual(bounded['failure_owned_capture_error'],'x'*1024)

    def test_menu_trace_requires_explicit_workload_before_any_device_access(self):
        argv=['miniapp_rotation_trial.py','--serial','fixture','--archive','missing.amr',
            '--output','unused','--menu-frame-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Menu native trace requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_menu_measurement_refuses_mixed_workloads_before_device_access(self):
        for flag in ('--chrome-actions','--overflow-motion-actions','--media-actions','--ime-actions',
                '--performance-actions','--session-actions','--home-confirm-actions','--dialog-actions',
                '--tab-departure-actions'):
            argv=['miniapp_rotation_trial.py','--serial','fixture','--archive','missing.amr',
                '--output','unused','--fixture-directory','unused','--menu-performance-actions',flag]
            with self.subTest(flag=flag),patch.object(sys,'argv',argv), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'menu-only performance'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_internal_panel_seam_rejects_underlying_page_pixels_in_every_rotation(self):
        class Image:
            def __init__(self,size,pixels):self.size=size;self.pixels=pixels
            def getpixel(self,point):return self.pixels.get(point,(241,243,244))
        for width,height,toolbar in ((568,1210,80),(1210,568,44),(266,960,80),(960,266,44)):
            for rotation in (0,90,180,270):
                size=(height,width) if rotation in (90,270) else (width,height)
                self.assertEqual(validate_panel_header_seam(Image(size,{}),width,height,toolbar,rotation)['page_marker_pixels'],0)
                point=scanout_point(12,toolbar+32,width,height,rotation)
                with self.assertRaisesRegex(AssertionError,'Webpage pixels leak'):
                    validate_panel_header_seam(Image(size,{point:(240,32,48)}),width,height,toolbar,rotation)
                with self.assertRaises(AssertionError):
                    validate_panel_header_seam(Image((1,1),{}),width,height,toolbar,rotation)

    def test_live_theme_border_checks_cover_both_palettes_and_all_rotations(self):
        class Image:
            def __init__(self,size,color,pixels=None):self.size=size;self.color=color;self.pixels=pixels or {}
            def getpixel(self,point):return self.pixels.get(point,self.color)
        for width,height,toolbar in ((568,1210,80),(1210,568,44),(280,936,80),(960,266,44)):
            for rotation in (0,90,180,270):
                size=(height,width) if rotation in (90,270) else (width,height)
                for dark,color in ((True,(41,42,45)),(False,(218,220,224))):
                    with self.subTest(size=size,rotation=rotation,dark=dark):
                        background=(41,42,45) if dark else (241,243,244)
                        pixels={scanout_point(x,y,width,height,rotation):background for x,y in (
                            (0,toolbar+32),(width-1,toolbar+32),(0,height-1),(width-1,height-1))}
                        address_width=width-8 if width<height else width-5*min(80,max(1,width//12))-8
                        address_height=32 if width<height else 36
                        if dark:
                            for y in (4,4+address_height-1):
                                pixels[scanout_point(4+address_width//2,y,width,height,rotation)]=(60,64,67)
                        result=validate_theme_borders(Image(size,color,pixels),width,height,toolbar,rotation,dark)
                        self.assertEqual(len(result['samples']),6)
                        self.assertEqual(len(result['corner_background']),4)
                        if dark:
                            with self.assertRaisesRegex(AssertionError,'Stale theme border'):
                                validate_theme_borders(Image(size,(80,84,87)),width,height,toolbar,rotation,dark)
                        stale=(218,220,224) if dark else (80,84,87)
                        with self.assertRaisesRegex(AssertionError,'Stale theme border'):
                            validate_theme_borders(Image(size,stale),width,height,toolbar,rotation,dark)
                        # Either stale address or stale panel borders must fail independently.
                        for point in ((width//2,4),(0,(toolbar+32+height)//2)):
                            if point[1]==4:
                                address_width=width-8 if width<height else width-5*min(80,max(1,width//12))-8
                                point=(4+address_width//2,4)
                            stale_pixels={**pixels,scanout_point(*point,width,height,rotation):stale}
                            with self.assertRaisesRegex(AssertionError,'Stale theme border'):
                                validate_theme_borders(Image(size,color,stale_pixels),width,height,toolbar,rotation,dark)
                        leaked={**pixels,scanout_point(0,height-1,width,height,rotation):(238,242,246)}
                        with self.assertRaisesRegex(AssertionError,'Webpage pixels leak through theme corners'):
                            validate_theme_borders(Image(size,color,leaked),width,height,toolbar,rotation,dark)

    def test_y07_refuses_first_sku_ancillary_actions_before_any_device_work(self):
        for flag in ('--session-actions','--home-confirm-actions','--ime-actions',
                '--overflow-motion-actions','--dialog-actions',
                '--tab-departure-actions'):
            argv=['miniapp_rotation_trial.py','--serial','fixture','--archive','missing.amr',
                '--output','unused','--device-profile','y07','--fixture-directory','unused',flag]
            with self.subTest(flag=flag),patch.object(sys,'argv',argv), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'first-SKU ancillary'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_y07_parameterized_media_and_chrome_can_reach_archive_checks_without_device_access(self):
        with tempfile.TemporaryDirectory() as directory:
            for extra in (['--media-actions'],['--media-actions','--gpu-actions'],
                    ['--media-actions','--media-native-only'],
                    ['--media-actions','--media-native-only','--y07-volume-actions'],
                    ['--chrome-actions'],['--chrome-actions','--gpu-actions'],
                    ['--menu-performance-actions'],['--menu-performance-actions','--gpu-actions'],
                    ['--performance-actions','--performance-heavy'],
                    ['--performance-actions','--performance-heavy','--gpu-actions']):
                argv=['miniapp_rotation_trial.py','--serial','fixture','--archive',str(Path(directory)/'missing.amr'),
                    '--output',str(Path(directory)/'unused'),'--device-profile','y07',
                    '--fixture-directory',directory,*extra]
                with self.subTest(extra=extra),patch.object(sys,'argv',argv), \
                        patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                    with self.assertRaises(FileNotFoundError):miniapp_rotation_trial.main()
                    adb.assert_not_called()

    def test_y07_physical_scroll_requires_the_full_bounded_workload_before_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused',
            '--device-profile','y07','--fixture-directory','unused','--performance-actions','--physical-scroll-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'Physical scroll requires'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_measured_y07_physical_workload_reaches_archive_checks_without_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused',
            '--device-profile','y07','--fixture-directory','unused','--performance-actions','--gpu-actions',
            '--performance-heavy','--performance-layout','native','--performance-rounds','1',
            '--performance-duration','10','--performance-sampling','edges','--performance-trace',
            '--performance-chromium-trace','--physical-scroll-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaises(FileNotFoundError):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_untraced_physical_workload_reaches_archive_checks_without_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused',
            '--device-profile','y07','--fixture-directory','unused','--performance-actions','--gpu-actions',
            '--performance-heavy','--performance-layout','native','--performance-rounds','1',
            '--performance-duration','10','--performance-sampling','full','--physical-scroll-untraced']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaises(FileNotFoundError):miniapp_rotation_trial.main()
            adb.assert_not_called()
        with patch.object(sys,'argv',[*argv,'--native-process-sampler']),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaises(FileNotFoundError):miniapp_rotation_trial.main()
            adb.assert_not_called()
        for option,value in (('--performance-layout','rotate90'),('--performance-rounds','3'),
            ('--performance-duration','20'),('--performance-sampling','edges')):
            invalid=list(argv);invalid[invalid.index(option)+1]=value
            with self.subTest(option=option),patch.object(sys,'argv',invalid),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Untraced physical scroll requires'):miniapp_rotation_trial.main()
                adb.assert_not_called()
        for flag in ('--performance-trace','--performance-chromium-trace','--performance-wayland-trace',
            '--performance-task-trace','--performance-main-frame-trace','--performance-paint-trace',
            '--performance-paint-recording-trace','--performance-paint-cache-trace'):
            with self.subTest(flag=flag),patch.object(sys,'argv',[*argv,flag]),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Untraced physical scroll requires'):miniapp_rotation_trial.main()
                adb.assert_not_called()
        with patch.object(sys,'argv',[*argv,'--physical-scroll-trace']),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaises(SystemExit):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_native_sampler_alone_is_rejected_before_archive_or_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--native-process-sampler']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(AssertionError,'requires untraced physical scroll'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_shader_cache_actions_require_its_isolated_gpu_fixture_before_device_access(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused',
            '--device-profile','y07','--fixture-directory','unused','--gpu-actions','--shader-cache-actions']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaises(FileNotFoundError):miniapp_rotation_trial.main()
            adb.assert_not_called()
        missing_gpu=[arg for arg in argv if arg!='--gpu-actions']
        wrong_sku=list(argv);wrong_sku[wrong_sku.index('y07')]='x7-landscape'
        for case in (missing_gpu,wrong_sku,[*argv,'--performance-actions'],[*argv,'--startup-observations'],
                [*argv,'--chrome-actions'],[*argv,'--media-actions']):
            with self.subTest(case=case),patch.object(sys,'argv',case), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Shader cache checks require'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_physical_gpu_task_trace_is_an_explicit_isolated_y07_diagnostic(self):
        argv=['trial','--serial','fixture','--archive','missing.amr','--output','unused',
            '--device-profile','y07','--fixture-directory','unused','--performance-actions','--gpu-actions',
            '--performance-heavy','--performance-layout','native','--performance-rounds','1',
            '--performance-duration','10','--performance-sampling','edges','--performance-trace',
            '--performance-chromium-trace','--physical-scroll-trace','--performance-gpu-raster-trace',
            '--performance-task-trace','--performance-wayland-trace']
        with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaises(FileNotFoundError):miniapp_rotation_trial.main()
            adb.assert_not_called()
        invalid=[list(argv) for _ in range(3)]
        for case,flag in zip(invalid,('--gpu-actions','--performance-task-trace','--performance-wayland-trace')):
            case.remove(flag)
        wrong_sku=list(argv);wrong_sku[wrong_sku.index('y07')]='x7-landscape';invalid.append(wrong_sku)
        for flag in ('--performance-main-frame-trace','--performance-paint-trace',
                '--performance-paint-recording-trace','--performance-paint-cache-trace'):
            invalid.append([*argv,flag])
        invalid.append([*argv,'--performance-stack-engine','unused'])
        for case in invalid:
            with self.subTest(argv=case),patch.object(sys,'argv',case), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Physical GPU task trace'):miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_y07_oracle_has_independent_layouts_and_one_scanout_orientation(self):
        config=dict(width=568,height=1210,direction=180,tp_direction=180,tp_xoffset=0,tp_yoffset=0)
        modes,size=rotation_profile('y07',config)
        self.assertEqual(size,(568,1210))
        self.assertEqual(modes['native'],(568,1210,180))
        self.assertEqual(modes['rotate90'],(1210,568,270))
        self.assertEqual(modes['rotate180'],(568,1210,0))
        self.assertEqual(modes['rotate270'],(1210,568,90))
        for width,height,rotation in modes.values():
            corners={scanout_point(x,y,width,height,rotation)
                for x,y in ((0,0),(width-1,0),(0,height-1),(width-1,height-1))}
            self.assertEqual(corners,{(0,0),(567,0),(0,1209),(567,1209)})
            self.assertEqual(len({raw_point(x,y,width,height,rotation,(0,568,0,1210))
                for x,y in ((0,0),(width-1,0),(0,height-1),(width-1,height-1))}),4)
        for key in config:
            invalid=dict(config);invalid[key]+=1
            with self.subTest(key=key),self.assertRaises(AssertionError):rotation_profile('y07',invalid)
        with self.assertRaises(AssertionError):rotation_profile('unknown',config)

    def test_y02_oracle_is_not_the_cropped_orange_profile(self):
        config=dict(width=936,height=280,direction=270,tp_direction=270,tp_xoffset=0,tp_yoffset=0)
        modes,size=rotation_profile('y02',config)
        self.assertEqual(size,(280,936))
        self.assertEqual(modes,{'native':(936,280,270),'rotate90':(280,936,0),
            'rotate180':(936,280,90),'rotate270':(280,936,180)})
        for width,height,rotation in modes.values():
            self.assertEqual({scanout_point(x,y,width,height,rotation)
                for x,y in ((0,0),(width-1,0),(0,height-1),(width-1,height-1))},
                {(0,0),(279,0),(0,935),(279,935)})
            self.assertEqual({raw_point(x,y,width,height,rotation,(0,279,0,935))
                for x,y in ((0,0),(width-1,0),(0,height-1),(width-1,height-1))},
                {(0,0),(279,0),(0,935),(279,935)})
        for key in config:
            invalid=dict(config);invalid[key]+=1
            with self.subTest(key=key),self.assertRaises(AssertionError):rotation_profile('y02',invalid)
        with self.assertRaises(AssertionError):rotation_profile('x7-landscape',config)

    def test_rotation_last_row_uses_actual_clamped_short_screen_scroll(self):
        from miniapp_rotation_trial import rotation_option_point
        self.assertEqual(rotation_option_point(3,936,280,44),((468,248),True))
        self.assertEqual(rotation_option_point(3,960,266,44),((480,234),True))
        self.assertEqual(rotation_option_point(3,1210,568,44),((605,276),False))
        self.assertEqual(rotation_option_point(3,280,936,80),((140,312),False))
        for width,height in ((936,280),(960,266),(568,1210),(280,936)):
            toolbar=80 if width<height else 44
            for index in range(4):
                (x,y),scroll=rotation_option_point(index,width,height,toolbar)
                offset=max(0,232-(height-toolbar-32)) if scroll else 0
                top=toolbar+40+index*56-offset
                self.assertEqual(x,width/2)
                self.assertTrue(toolbar+32<y<height and top<y<top+48)

    def test_all_rotation_modes_preserve_existing_non_database_app_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'test.amr';archive.write_bytes(b'preflight-only')
            for index,extra in enumerate(([],['--media-actions'],['--ime-actions'],['--menu-performance-actions'])):
                query='?ime=1' if '--ime-actions' in extra else '?performance=1' if '--menu-performance-actions' in extra else ''
                url='http://127.0.0.1:49153/rotation-seat.html'+query
                receipt={'appid':'8001237796221269','archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
                    'gpu_mode':'off','touch_trial':True,'diagnostics':True,'diagnostic_capture':True,
                    'test_url':url,'keyboard_backend':'global','mpp_backend':'direct','mpp_cpu_output':True,
                    'mpp_cpu_cacheable':True,'distribution_variant':'cpu-clean'}
                seal_launch_fixture(archive,receipt)
                (root/'package-receipt.json').write_text(json.dumps(receipt));calls=[]
                @legacy_transport
                def adb(command,**_):
                    self.assertEqual(command[3],'shell');value=command[4];calls.append(value)
                    if value=='uname -m':return 'aarch64'
                    if value=='hostname':return 'YoudaoDictionaryPen-fixture'
                    if value.startswith('pidof '):return ''
                    if value.endswith('echo free'):return 'occupied'
                    self.fail('Preflight skipped whole-app data protection: '+value)
                argv=['miniapp_rotation_trial.py','--serial','fixture','--archive',str(archive),
                    '--output',str(root/('out-'+str(index))),'--fixture-directory',str(root),*extra]
                with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output',side_effect=adb):
                    with self.assertRaisesRegex(AssertionError,'unoccupied app/data path'):miniapp_rotation_trial.main()
                self.assertFalse(any(v.startswith(('miniapp_cli ','kill ','rm ','mkdir ')) for v in calls))

    def test_real_reverse_injector_requires_current_readonly_admission_at_each_down(self):
        source=Path(__file__).resolve().parents[2]/'tools/diagnostics/evdev_touch_injector.c'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);wrapper=root/'wrapper.c';binary=root/'touch'
            wrapper.write_text('#define main injector_main\n#include '+json.dumps(str(source))+'''
#undef main
static int enabled;
int nanosleep(const struct timespec *a, struct timespec *b) {
  (void)a; (void)b;
  const char *path=getenv("PEN_TEST_REVOKE_FILE");
  if(enabled && path && *path) {
    enabled=0;
    int fd=open(path,O_WRONLY);
    const char *value=getenv("PEN_TEST_REVOKE_VALUE");
    if(fd<0 || !value || pwrite(fd,value,strlen(value),0)!=(ssize_t)strlen(value)) abort();
    close(fd);
  }
  return 0;
}
int main(int argc,char **argv) { enabled=1;return injector_main(argc,argv); }
''')
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-pie','-no-pie',str(wrapper),'-o',str(binary)],check=True,timeout=30)
            events=root/'events';gate=root/'gate';session=root/'session';token='a'*32
            def run(permission='1',expected=token,revoke=None,timed=False):
                events.write_bytes(b'');gate.write_text(permission);gate.chmod(0o600)
                session.write_text(token);session.chmod(0o600)
                env=dict(os.environ,PEN_TEST_REVOKE_FILE=str(revoke) if revoke else '',
                    PEN_TEST_REVOKE_VALUE='0' if revoke==gate else 'b'*32,
                    ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
                result=subprocess.run([str(binary),str(events),'swipe-reverse-timed' if timed else 'swipe-reverse',str(gate),str(session),expected,
                    '10','20','100','30','12','120'],env=env,capture_output=True,text=True,timeout=5)
                records=list(struct.iter_unpack('llHHi',events.read_bytes()))
                contacts=[r[-1] for r in records if r[2:4]==(3,57)]
                self.assertNotIn('Sanitizer',result.stderr)
                response=json.loads(result.stdout)
                self.assertEqual(response['reverse_swipe_status'],result.returncode)
                if timed:
                    self.assertEqual(response['clock'],'CLOCK_MONOTONIC')
                    windows=response['windows_ns'];self.assertEqual(len(windows),2)
                    if not result.returncode:
                        self.assertTrue(0<windows[0][0]<windows[0][1]<windows[1][0]<windows[1][1])
                    elif revoke:
                        self.assertTrue(0<windows[0][0]<windows[0][1])
                        self.assertEqual(windows[1],[0,0])
                    else:self.assertEqual(windows,[[0,0],[0,0]])
                else:self.assertEqual(response,{'reverse_swipe_status':result.returncode})
                return result.returncode,contacts
            self.assertEqual(run(),(0,[20000,-1,20001,-1]))
            self.assertEqual(run(permission='0'),(1,[]))
            self.assertEqual(gate.read_text(),'0','Admission must never be forced enabled')
            self.assertEqual(run(expected='b'*32),(1,[]))
            self.assertEqual(run(revoke=gate),(1,[20000,-1]))
            self.assertEqual(run(revoke=session),(1,[20000,-1]))
            self.assertEqual(run(timed=True),(0,[20000,-1,20001,-1]))
            self.assertEqual(run(permission='0',timed=True),(1,[]))
            self.assertEqual(run(revoke=gate,timed=True),(1,[20000,-1]))
            self.assertEqual(run(revoke=session,timed=True),(1,[20000,-1]))

    def test_interruption_evidence_cannot_be_just_a_flag_or_a_zero_offset(self):
        good='Pen overflow begin page=1 offset=200.5 visible_x=-440 model_x=-440 interrupted=1'
        self.assertEqual(interrupted_begins(good)[0]['offset'],200.5)
        for bad in ('',good.replace('model_x=-440','model_x=-640'),good.replace('interrupted=1','interrupted=0'),
                good.replace('200.5','0'),good.replace('200.5','nan')):
            with self.subTest(bad=bad),self.assertRaises(AssertionError):interrupted_begins(bad)

    def test_tab_departure_targets_match_each_toolbar_and_responsive_list(self):
        for width,height,toolbar in ((960,266,44),(266,960,80),(1210,568,44),(568,1210,80)):
            controls=tab_controls(width,height,toolbar)
            for key in ('tabs','new'):
                x,y=controls[key]
                self.assertTrue(0<x<width and (42 if width<height else 4)<y<toolbar)
            for key in ('first','close'):
                x,y=controls[key]
                self.assertTrue((0 if width<height else width-width//2)<x<width and toolbar<y<toolbar+64)
            self.assertLess(controls['tabs'][0],controls['new'][0])
        self.assertEqual(tab_controls(960,266,44)['tabs'],(760,22))
        self.assertEqual(tab_controls(960,266,44)['new'],(840,22))
        with self.assertRaises(AssertionError):tab_controls(266,960,44)

    def test_departure_fixture_uses_the_declared_origin_not_a_live_site(self):
        self.assertEqual(departure_url('http://192.168.100.110:49153/rotation-seat.html?departure=1&gpu=1'),
            'http://192.168.100.110:49153/dialog-seat.html?leave=1')
        for url in ('https://example.test/rotation-seat.html','http://127.0.0.1:49153/other.html',
                'http://user@127.0.0.1:49153/rotation-seat.html','http://127.0.0.1:49153/rotation-seat.html#fragment'):
            with self.subTest(url=url),self.assertRaises(AssertionError):departure_url(url)

    def test_capture_waits_only_for_explicit_pre_lease_busy_and_is_bounded(self):
        busy='DRM capture lease busy\nCAPTURE_STATUS:75'
        run=Mock(side_effect=[busy,busy,'{"released":true}\nCAPTURE_STATUS:0'])
        with patch('miniapp_rotation_trial.time.sleep') as sleep:
            self.assertEqual(acquire_capture(run),{'released':True,'lease_busy_retries':2})
            self.assertEqual(sleep.call_count,2)
        run=Mock(return_value=busy)
        with patch('miniapp_rotation_trial.time.sleep') as sleep,self.assertRaises(CaptureLeaseBusy):
            acquire_capture(run)
        self.assertEqual(run.call_count,11)
        self.assertEqual(sleep.call_count,10)
        for invalid in ('CAPTURE_STATUS:75','DRM capture failed: Device or resource busy\nCAPTURE_STATUS:1',
                        'DRM capture connect: No such file or directory\nCAPTURE_STATUS:1'):
            run=Mock(return_value=invalid)
            with patch('miniapp_rotation_trial.time.sleep') as sleep,self.assertRaises(AssertionError):
                acquire_capture(run)
            self.assertEqual(run.call_count,1);sleep.assert_not_called()

    def test_capture_failure_preserves_remote_status_and_diagnostic(self):
        self.assertEqual(capture_response('{"released":true}\nCAPTURE_STATUS:0'),{'released':True})
        for raw in ('','CAPTURE_STATUS:1','DRM capture connect: No such file or directory\nCAPTURE_STATUS:1',
                    '{}\nCAPTURE_STATUS:2','warning\n{}\nCAPTURE_STATUS:0','garbled\nCAPTURE_STATUS:0','[]\nCAPTURE_STATUS:0'):
            with self.subTest(raw=raw),self.assertRaises(AssertionError):capture_response(raw)
        with self.assertRaisesRegex(AssertionError,'No such file or directory'):
            capture_response('DRM capture connect: No such file or directory\nCAPTURE_STATUS:1')

    def test_portrait_chrome_targets_stay_in_their_native_regions(self):
        for width,height in ((266,960),(568,1210),(280,936)):
            points=chrome_points(width,height,80)
            for x,y in points['buttons']:
                self.assertTrue(0<x<width and 42<y<80)
            for x,y in points['menu']:
                self.assertTrue(0<x<width and 80<y<height-height//5-20)
            for x,y in points['tab_rows']:
                self.assertTrue(0<x<width and 80<y<height-height//5)
            self.assertEqual(len(points['menu']),6)
            self.assertEqual(len({round(x,2) for x,y in points['menu']}),2)
            self.assertEqual(len({round(y,2) for x,y in points['menu']}),3)
        with self.assertRaises(AssertionError):chrome_points(266,960,44)

    def test_landscape_chrome_targets_and_scrolled_language_are_visible(self):
        for width,height in ((960,266),(1210,568)):
            points=chrome_points(width,height,44)
            self.assertEqual(len({x for x,y in points['menu']}),3)
            self.assertEqual(len({y for x,y in points['menu']}),2)
            for x,y in points['buttons']:
                self.assertTrue(width-400<x<width and 4<y<40)
            for x,y in points['menu']:
                self.assertTrue(width-width*2//3<x<width and 44<y<height-20)
            offset=max(0,6*56+8-(height-44-32-2))
            self.assertTrue(76<points['rows'][4][1]-offset<height)

    def test_rotation_refuses_either_occupied_install_root_before_mutation(self):
        from test_ordinary_package_trial import write_preflight_archive
        for occupied in ('/secondary/','/userdisk/miniapp/','/userdata/miniapp/'):
            with self.subTest(occupied=occupied),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);archive=write_preflight_archive(root)
                path=root/'package-receipt.json';receipt=json.loads(path.read_text())
                receipt.update(diagnostics=True,diagnostic_capture=True,diagnostic_timeout_seconds=600,
                    test_url='http://127.0.0.1:49153/rotation-seat.html')
                path.write_text(json.dumps(receipt));calls=[]
                @legacy_transport
                def adb(command,**unused):
                    self.assertEqual(command[:4],['adb','-s','chosen-serial','shell'])
                    text=command[4];calls.append(text)
                    if text=='uname -m':return 'aarch64'
                    if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                    if text.startswith('pidof '):return ''
                    if text.endswith('echo free'):return 'occupied' if occupied in text else 'free'
                    self.fail('Unexpected device operation: '+text)
                argv=['trial','--serial','chosen-serial','--archive',str(archive),'--output',str(root/'out')]
                with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output',side_effect=adb), \
                        patch('miniapp_rotation_trial.subprocess.run') as run:
                    with self.assertRaisesRegex(AssertionError,'unoccupied app/data path'):miniapp_rotation_trial.main()
                    run.assert_not_called()
                self.assertFalse(any(text.startswith(('miniapp_cli ','kill ','rm ','mkdir ')) for text in calls))

    def test_legacy_transport_cannot_hide_remote_failure_before_rotation_install(self):
        from test_ordinary_package_trial import write_preflight_archive
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            path=root/'package-receipt.json';receipt=json.loads(path.read_text())
            receipt.update(diagnostics=True,diagnostic_capture=True,diagnostic_timeout_seconds=600,
                test_url='http://127.0.0.1:49153/rotation-seat.html')
            path.write_text(json.dumps(receipt));calls=[]
            @legacy_transport
            def device(command,**unused):
                self.assertEqual(command[:4],['adb','-s','chosen-serial','shell'])
                calls.append(command[4]);self.assertEqual(command[4],'uname -m')
                return RemoteResult('aarch64',19)
            argv=['trial','--serial','chosen-serial','--archive',str(archive),'--output',str(root/'out')]
            with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output',side_effect=device), \
                    patch('miniapp_rotation_trial.subprocess.run') as mutation:
                with self.assertRaises(subprocess.CalledProcessError) as failure:miniapp_rotation_trial.main()
                self.assertEqual(failure.exception.returncode,19);mutation.assert_not_called()
            self.assertEqual(calls,['uname -m'])

    def test_registered_id_without_package_files_refuses_before_any_device_write(self):
        from test_ordinary_package_trial import write_preflight_archive
        app='8001237796221269'
        for registered in (app,int(app),'0'+app,float(app),None):
            with self.subTest(registered=registered),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);archive=write_preflight_archive(root)
                path=root/'package-receipt.json';receipt=json.loads(path.read_text())
                receipt.update(diagnostics=True,diagnostic_capture=True,diagnostic_timeout_seconds=600,
                    test_url='http://127.0.0.1:49153/rotation-seat.html')
                path.write_text(json.dumps(receipt));calls=[]
                @legacy_transport
                def adb(command,**unused):
                    self.assertEqual(command[:4],['adb','-s','guard-fixture','shell'])
                    text=command[4];calls.append(text)
                    if text=='uname -m':return 'aarch64'
                    if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                    if text.startswith('pidof '):return ''
                    if text.endswith('echo free'):return 'free'
                    if text=='cat /etc/miniapp/resources/cfg.json':
                        return json.dumps(dict(screen=dict(width=960,height=266,direction=270),
                            device=dict(tp='/dev/input/by-path/hyn_ts')))
                    if text=='cat /etc/miniapp/resources/local_packages.json':
                        return json.dumps(dict(PackageList=[dict(id='1234567890',Category='HOME',SystemApp=True),
                            dict(id=registered,Category='APP',SystemApp=False)]))
                    self.fail('Unexpected device operation: '+text)
                argv=['trial','--serial','guard-fixture','--archive',str(archive),'--output',str(root/'out')]
                with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output',side_effect=adb), \
                        patch('miniapp_rotation_trial.subprocess.run') as run:
                    with self.assertRaisesRegex(AssertionError,'preserve existing application'):miniapp_rotation_trial.main()
                    run.assert_not_called()
                self.assertFalse(any(text.startswith(('miniapp_cli ','kill ','rm ','mkdir ')) for text in calls))
    def test_known_contacts(self):
        crop=(113,378,0,960)
        self.assertEqual(raw_point(0,0,960,266,270,crop),(113,960))
        self.assertEqual(raw_point(959,265,960,266,270,crop),(378,0))
        self.assertEqual(raw_point(0,0,266,960,0,crop),(113,0))
        self.assertEqual(raw_point(265,959,266,960,0,crop),(378,960))
        self.assertEqual(raw_point(0,0,960,266,90,crop),(378,0))
        self.assertEqual(raw_point(0,0,266,960,180,crop),(378,960))

    def test_framebuffer_corner_mapping(self):
        for width,height,rotation in ((960,266,270),(266,960,0),(960,266,90),(266,960,180)):
            corners=[scanout_point(x,y,width,height,rotation)
                     for x,y in ((0,0),(width-1,0),(0,height-1),(width-1,height-1))]
            self.assertEqual(set(corners),{(0,0),(265,0),(0,959),(265,959)})
        self.assertEqual(scanout_point(0,0,960,266,270),(0,959))
        self.assertEqual(scanout_point(0,0,960,266,90),(265,0))

if __name__=='__main__':unittest.main()
