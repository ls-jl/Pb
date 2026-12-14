# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import unittest
import base64
import json
from pathlib import Path
import tempfile
import os
import subprocess
from unittest.mock import patch
from memory_trace import source_dumps,read_trace_stream
from pipeline_trace import PipelineTrace,analyze_gpu_task_timings


def dump(at,pid,uid,size):
    return {'ts':at,'pid':pid,'id':uid,'ph':'v','args':{'dumps':{'allocators':{
        'parkable_strings':{'attrs':{'uncompressed_size':{'value':format(size,'x')}}},
        'parkable_strings/child':{'attrs':{'uncompressed_size':{'value':'ffff'}}}}}}}


class Trace(unittest.TestCase):
    def test_touch_input_window_is_short_and_excludes_draw_task_and_page_categories(self):
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser(data=b'\x0a\x00',encoded=True);calls=[]
            trace=PipelineTrace(browser,calls.append,Path(root)/'touch',touch_input=True)
            trace('start')
            for elapsed in (0,1000,1999):trace.tick(elapsed)
            self.assertFalse(any(method=='Tracing.end' for method,_ in browser.calls))
            trace.tick(2000);trace.tick(2400)
            trace('stop');trace.close()
            config=next(params for method,params in browser.calls if method=='Tracing.start')['traceConfig']
            self.assertEqual(config['includedCategories'],['input','latencyInfo'])
            self.assertEqual(config['excludedCategories'],['*'])
            self.assertEqual(config['traceBufferSizeInKb'],8192)
            self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
            self.assertEqual(trace.receipt['touch_input_window_ms'],2000)
            self.assertEqual(trace.receipt['end_requested_elapsed_ms'],2000)
            self.assertEqual(calls,['start','stop'])
            self.assertEqual(sum(m=='Tracing.end' for m,_ in browser.calls),1)
            self.assertEqual(sum(m=='IO.close' for m,_ in browser.calls),1)

    def test_touch_window_rejects_noisy_mixes_missing_deadline_and_lost_trace(self):
        flags=('gpu_raster','input_scrolling','wayland','task_timing','main_frame','paint',
               'paint_recording','paint_cache','shader_timing','paint_layer_window','paint_fragments')
        for name in flags:
            with self.subTest(flag=name),tempfile.TemporaryDirectory() as root:
                browser=self.browser()
                with self.assertRaises(AssertionError):
                    PipelineTrace(browser,lambda _:None,Path(root)/'touch',touch_input=True,**{name:True})
                self.assertEqual(browser.closed,1);self.assertFalse(browser.calls)
        for lost,elapsed in ((False,None),(True,2000),(False,3001),(False,float('nan'))):
            with self.subTest(lost=lost,elapsed=elapsed),tempfile.TemporaryDirectory() as root:
                browser=self.browser(lost=lost);path=Path(root)/'touch'
                trace=PipelineTrace(browser,lambda _:None,path,touch_input=True);trace('start')
                with self.assertRaises((AssertionError,RuntimeError)):
                    if elapsed is not None:trace.tick(elapsed)
                    trace('stop')
                trace.close()
                self.assertFalse(path.exists());self.assertIsNone(trace.receipt)
                self.assertEqual(sum(m=='Tracing.end' for m,_ in browser.calls),1)
                self.assertEqual(sum(m=='IO.close' for m,_ in browser.calls),1)

    def test_early_close_releases_trace_stream_without_exporting_or_replacing_error(self):
        for lost in (False,True):
            with self.subTest(lost=lost),tempfile.TemporaryDirectory() as root:
                browser=self.browser(lost=lost);path=Path(root)/'touch'
                trace=PipelineTrace(browser,lambda _:None,path,touch_input=True);trace('start')
                trace.close();trace.close()
                self.assertFalse(path.exists());self.assertEqual(browser.closed,1)
                self.assertEqual(sum(m=='Tracing.end' for m,_ in browser.calls),1)
                self.assertEqual(sum(m=='IO.close' for m,_ in browser.calls),1)

    def test_fragment_trace_is_separate_explicit_registered_and_stays_bounded(self):
        category='disabled-by-default-blink.debug.layout'
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser(data=b'\x0a\x00',encoded=True,categories=(category,))
            trace=PipelineTrace(browser,lambda _:None,Path(root)/'trace',main_frame=True,paint=True,
                input_scrolling=True,paint_recording=True,paint_cache=True,paint_layer_window=True,paint_fragments=True)
            trace('start');trace.tick(2010);trace('stop');trace.close()
            config=next(params for method,params in browser.calls if method=='Tracing.start')['traceConfig']
            self.assertIn(category,config['includedCategories'])
            self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
            self.assertEqual(trace.receipt['paint_fragment_category'],category)
            self.assertTrue(trace.receipt['paint_fragment_category_registered'])
            self.assertEqual(trace.receipt['paint_layer_window_ms'],2000)
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser(data=b'\x0a\x00',encoded=True);trace=PipelineTrace(browser,lambda _:None,Path(root)/'trace')
            trace('start');trace('stop');trace.close()
            self.assertNotIn(category,browser.calls[0][1]['traceConfig']['includedCategories'])
            self.assertIsNone(trace.receipt['paint_fragment_category'])
        for missing_layer in (True,False):
            with tempfile.TemporaryDirectory() as root:
                browser=self.browser()
                if missing_layer:
                    with self.assertRaises(AssertionError):PipelineTrace(browser,lambda _:None,Path(root)/'trace',paint_fragments=True)
                else:
                    trace=PipelineTrace(browser,lambda _:None,Path(root)/'trace',main_frame=True,paint=True,
                        input_scrolling=True,paint_recording=True,paint_cache=True,paint_layer_window=True,paint_fragments=True)
                    with self.assertRaisesRegex(AssertionError,'Fragment trace category'):trace('start')
                    trace.close()
                self.assertEqual(browser.closed,1)
                self.assertFalse((Path(root)/'trace').exists())

    def test_layer_window_ends_only_chromium_early_and_exports_after_native_stop(self):
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser(data=b'\x0a\x00',encoded=True);calls=[]
            trace=PipelineTrace(browser,calls.append,Path(root)/'trace',main_frame=True,paint=True,
                input_scrolling=True,paint_recording=True,paint_cache=True,paint_layer_window=True)
            trace('start')
            for elapsed in (0,1000,1999):trace.tick(elapsed)
            self.assertFalse(any(method=='Tracing.end' for method,_ in browser.calls))
            for elapsed in (2010,2200,9999):trace.tick(elapsed)
            self.assertEqual(calls,['start'])
            self.assertFalse(any(method=='IO.read' for method,_ in browser.calls))
            trace('stop');trace.close()
            self.assertEqual(calls,['start','stop'])
            self.assertEqual(sum(method=='Tracing.end' for method,_ in browser.calls),1)
            self.assertEqual(trace.receipt['buffer_kib'],16384)
            self.assertEqual(trace.receipt['paint_layer_window_ms'],2000)
            self.assertEqual(trace.receipt['end_requested_elapsed_ms'],2010)
            self.assertEqual(trace.receipt['paint_layer_category'],'disabled-by-default-blink.debug')
            self.assertIn('disabled-by-default-blink.debug',browser.calls[0][1]['traceConfig']['includedCategories'])

    def test_layer_window_loss_and_early_failure_still_close_the_stream(self):
        for lost,operation in ((True,'stop'),(False,'close')):
            with self.subTest(lost=lost,operation=operation),tempfile.TemporaryDirectory() as root:
                browser=self.browser(data=b'\x0a\x00',encoded=True,lost=lost);path=Path(root)/'trace'
                trace=PipelineTrace(browser,lambda _:None,path,main_frame=True,paint=True,
                    input_scrolling=True,paint_recording=True,paint_cache=True,paint_layer_window=True)
                trace('start');trace.tick(2000)
                if operation=='stop':
                    with self.assertRaisesRegex(RuntimeError,'lost events'):trace('stop')
                trace.close();self.assertFalse(path.exists());self.assertIsNone(trace.receipt)
                self.assertEqual(sum(method=='Tracing.end' for method,_ in browser.calls),1)
                self.assertEqual(sum(method=='IO.close' for method,_ in browser.calls),1)

    def test_window_cannot_silently_continue_on_missing_or_bad_clock(self):
        for elapsed in (True,float('nan'),-1,3001):
            with self.subTest(elapsed=elapsed),tempfile.TemporaryDirectory() as root:
                browser=self.browser();trace=PipelineTrace(browser,lambda _:None,Path(root)/'trace',main_frame=True,
                    paint=True,input_scrolling=True,paint_recording=True,paint_cache=True,paint_layer_window=True)
                trace('start')
                with self.assertRaises(AssertionError):trace.tick(elapsed)
                trace.close()
                self.assertFalse((Path(root)/'trace').exists())

    def test_real_gpu_timing_analyzer_separates_dependencies_dispatch_and_batch(self):
        rows=[{'swap_trace_id':identity,'posted_ns':1000000,'ready_ns':3000000,
            'started_ns':6000000,'swap_start_ns':10000000} for identity in ('10','11')]
        result=analyze_gpu_task_timings(rows,['10','11'])
        self.assertEqual(result['frames'],2)
        self.assertEqual({name:row['p95_ms'] for name,row in result['stages'].items()},
            {'dependencies':2,'runnable_wait':3,'batch_before_swap':4,'posted_to_swap':9})
        self.assertEqual(analyze_gpu_task_timings(rows,['10'])['frames'],1)
        for changed,expected in ((rows[:1],['10','11']),(rows+rows[:1],['10','11']),
                ([{**rows[0],'started_ns':0}],['10']),([{**rows[0],'ready_ns':8000000}],['10']),
                ([{**rows[0],'posted_ns':True}],['10']),(rows,['10','10'])):
            with self.assertRaises(AssertionError):analyze_gpu_task_timings(changed,expected)

    def test_marker_matching_not_rewritten_guid_or_nested_sum(self):
        events=[dump(1,1,'0x0',100),{'ts':10,'args':{'sync_id':'pen-memory-busy'}},
                dump(11,1,'0x1',40),dump(11,2,'0x1',2),dump(12,1,'0x1',40),
                {'ts':20,'args':{'sync_id':'pen-memory-idle'}},dump(21,1,'0x2',0)]
        result=source_dumps({'traceEvents':events},['busy','idle'])
        self.assertEqual(sum(row['uncompressed_size'] for row in result['busy']),42)
        self.assertEqual(result['idle'][0]['uncompressed_size'],0)

    def test_missing_evidence_is_not_success(self):
        with self.assertRaises(RuntimeError): source_dumps({'traceEvents':[]},['busy'])

    def browser(self,data=b'{"traceEvents":[{"name":"fixture"}]}',lost=False,encoded=False,categories=('disabled-by-default-skia.shaders',)):
        class Browser:
            def __init__(self):
                self.events=[{'method':'Tracing.tracingComplete','params':{'stream':'fixture','dataLossOccurred':lost,'traceFormat':'proto'}}]
                self.calls=[];self.closed=0
            def call(self,method,params=None):
                self.calls.append((method,params))
                if method=='Tracing.getCategories':return {'categories':list(categories)}
                if method=='IO.read':return {'data':base64.b64encode(data).decode() if encoded else data.decode(),
                    'base64Encoded':encoded,'eof':True}
                return {}
            def close(self):self.closed+=1
        return Browser()

    def test_bounded_stream_consumes_completion_and_closes_on_loss_or_overflow(self):
        for encoded in (False,True):
            browser=self.browser(encoded=encoded)
            self.assertTrue(json.loads(read_trace_stream(browser))['traceEvents'])
            self.assertFalse(browser.events)
            self.assertEqual(browser.calls[-1][0],'IO.close')
        for lost,limit,message in ((True,1000,'lost events'),(False,1,'bounded stream')):
            browser=self.browser(lost=lost)
            with self.assertRaisesRegex(RuntimeError,message):read_trace_stream(browser,limit)
            self.assertEqual(browser.calls[-1][0],'IO.close')

    def test_pipeline_is_explicit_bounded_and_exports_after_native_stop(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'pipeline.pftrace';browser=self.browser(data=b'\x0a\x01\x00',encoded=True);native_calls=[]
            def native(operation):
                native_calls.append(operation)
                if operation=='start':self.assertEqual(browser.calls[-1][0],'Tracing.start')
                if operation=='stop':self.assertFalse(path.exists())
                return {'native':operation}
            trace=PipelineTrace(browser,native,path)
            self.assertFalse(browser.calls)
            trace('start');trace('stop')
            self.assertEqual(trace('read'),{'native':'read'})
            self.assertEqual(native_calls,['start','stop','read'])
            config=browser.calls[0][1]['traceConfig']
            self.assertEqual(config['recordMode'],'recordUntilFull')
            self.assertEqual(config['traceBufferSizeInKb'],8192)
            self.assertEqual(browser.calls[0][1]['streamFormat'],'proto')
            self.assertEqual(config['includedCategories'],['viz','graphics.pipeline'])
            self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
            self.assertEqual(path.stat().st_mode&0o777,0o600)
            self.assertEqual(trace.receipt['bytes'],path.stat().st_size)
            trace.close();trace.close();self.assertEqual(browser.closed,1)
            with self.assertRaises(AssertionError):PipelineTrace(self.browser(),native,path)

    def test_pipeline_failure_closes_session_without_exporting_lost_data(self):
        for task_timing in (False,True):
            with tempfile.TemporaryDirectory() as root:
                path=Path(root)/'failed.json';browser=self.browser(lost=True)
                trace=PipelineTrace(browser,lambda operation:None,path,task_timing=task_timing)
                trace('start')
                with self.assertRaisesRegex(RuntimeError,'lost events'):trace('stop')
                trace.close();self.assertFalse(path.exists());self.assertIsNone(trace.receipt)
                self.assertEqual(browser.closed,1)
                self.assertEqual(sum(method=='Tracing.end' for method,_ in browser.calls),1)

    def test_gpu_command_category_is_explicit_and_keeps_the_same_cap(self):
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser(data=b'\x0a\x01\x00',encoded=True)
            trace=PipelineTrace(browser,lambda _:None,Path(root)/'gpu.pftrace',gpu_raster=True)
            try:
                trace('start');trace('stop')
                config=browser.calls[0][1]['traceConfig']
                self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','gpu'])
                self.assertEqual(config['traceBufferSizeInKb'],8192)
                self.assertTrue(trace.receipt['gpu_raster_category'])
            finally:trace.close()

    def test_physical_input_category_is_explicit_and_keeps_the_same_cap(self):
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser(data=b'\x0a\x01\x00',encoded=True)
            trace=PipelineTrace(browser,lambda _:None,Path(root)/'input.pftrace',input_scrolling=True)
            try:
                trace('start');trace('stop')
                config=browser.calls[0][1]['traceConfig']
                self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','input.scrolling'])
                self.assertEqual(config['traceBufferSizeInKb'],8192)
                self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
                self.assertTrue(trace.receipt['input_scrolling_category'])
            finally:trace.close()

    def test_wayland_category_is_opt_in_and_keeps_the_original_limits(self):
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser(data=b'\x0a\x01\x00',encoded=True)
            trace=PipelineTrace(browser,lambda _:None,Path(root)/'wayland.pftrace',wayland=True)
            try:
                trace('start');trace('stop')
                config=browser.calls[0][1]['traceConfig']
                self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','wayland'])
                self.assertEqual(config['traceBufferSizeInKb'],8192)
                self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
                self.assertTrue(trace.receipt['wayland_category'])
            finally:trace.close()

    def test_task_timing_is_explicit_without_sampling_or_unbounded_categories(self):
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser(data=b'\x0a\x01\x00',encoded=True)
            trace=PipelineTrace(browser,lambda _:None,Path(root)/'tasks.pftrace',wayland=True,task_timing=True)
            try:
                trace('start');trace('stop')
                config=browser.calls[0][1]['traceConfig']
                self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','wayland','toplevel'])
                self.assertEqual(config['excludedCategories'],['*'])
                self.assertEqual(config['traceBufferSizeInKb'],16384)
                self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
                self.assertTrue(trace.receipt['task_timing_category'])
                self.assertEqual(trace.receipt['buffer_kib'],16384)
            finally:trace.close()

    def test_shader_timing_is_explicit_correlated_bounded_and_loss_checked(self):
        with tempfile.TemporaryDirectory() as root:
            invalid=[dict(shader_timing=True),dict(shader_timing=True,gpu_raster=True),
                dict(shader_timing=True,task_timing=True),dict(shader_timing=1,gpu_raster=True,task_timing=True),
                dict(shader_timing='yes',gpu_raster=True,task_timing=True),
                dict(shader_timing=True,gpu_raster=True,task_timing=True,main_frame=True)]
            for options in invalid:
                browser=self.browser()
                with self.subTest(options=options),self.assertRaisesRegex(AssertionError,'Shader timing requires'):
                    PipelineTrace(browser,lambda _:None,Path(root)/'invalid',**options)
                self.assertEqual(browser.closed,1);self.assertFalse(browser.calls)
            for enabled,lost in ((False,False),(True,False),(True,True)):
                path=Path(root)/f'{enabled}-{lost}.pftrace';browser=self.browser(data=b'\x0a\x00',encoded=True,lost=lost)
                trace=PipelineTrace(browser,lambda _:None,path,gpu_raster=True,task_timing=True,shader_timing=enabled)
                try:
                    trace('start');config=next(p['traceConfig'] for method,p in browser.calls if method=='Tracing.start')
                    self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','gpu','toplevel']+
                        (['disabled-by-default-skia.shaders'] if enabled else []))
                    self.assertEqual(config['excludedCategories'],['*'])
                    self.assertEqual(config['traceBufferSizeInKb'],16384)
                    self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
                    if lost:
                        with self.assertRaisesRegex(RuntimeError,'lost events'):trace('stop')
                        self.assertFalse(path.exists());self.assertIsNone(trace.receipt)
                    else:
                        trace('stop');self.assertEqual(trace.receipt['shader_timing_category'],enabled)
                        self.assertEqual(trace.receipt['shader_category_registered'],True if enabled else None)
                        self.assertEqual(trace.receipt['shader_category_name'],'disabled-by-default-skia.shaders' if enabled else None)
                    self.assertEqual(sum(m=='Tracing.getCategories' for m,_ in browser.calls),int(enabled))
                finally:trace.close()
            browser=self.browser(categories=())
            path=Path(root)/'missing-category.pftrace'
            trace=PipelineTrace(browser,lambda _:None,path,gpu_raster=True,task_timing=True,shader_timing=True)
            try:
                with self.assertRaisesRegex(AssertionError,'shader trace category is unavailable'):trace('start')
                self.assertEqual([m for m,_ in browser.calls],['Tracing.getCategories'])
                self.assertFalse(path.exists());self.assertIsNone(trace.receipt)
            finally:trace.close()

    @unittest.skipUnless((Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))/
        'third_party/skia/src/utils/SkEventTracer.cpp').is_file(),'Pinned Skia source unavailable; actual macro not verified')
    def test_actual_upstream_shader_macro_category_under_sanitizers(self):
        from pipeline_trace import SHADER_TRACE_CATEGORY
        source=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))/'third_party/skia'
        with tempfile.TemporaryDirectory() as temporary:
            binary=Path(temporary)/'skia-category'
            subprocess.run(['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
                '-DSK_RELEASE','-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(source),
                str(Path(__file__).with_name('skia_shader_category_test.cc')),
                str(source/'src/utils/SkEventTracer.cpp'),'-o',str(binary)],check=True,timeout=30)
            result=subprocess.check_output([str(binary)],text=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.strip(),SHADER_TRACE_CATEGORY)

    def test_main_frame_category_is_explicit_bounded_and_still_rejects_loss(self):
        for enabled,lost in ((False,False),(True,False),(True,True)):
            with tempfile.TemporaryDirectory() as root:
                path=Path(root)/'main.pftrace';browser=self.browser(data=b'\x0a\x01\x00',encoded=True,lost=lost)
                trace=PipelineTrace(browser,lambda _:None,path,wayland=True,main_frame=enabled)
                try:
                    trace('start')
                    config=browser.calls[0][1]['traceConfig']
                    self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','wayland']+(['benchmark'] if enabled else []))
                    self.assertEqual(config['traceBufferSizeInKb'],16384 if enabled else 8192)
                    self.assertEqual(config['excludedCategories'],['*'])
                    self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
                    if lost:
                        with self.assertRaisesRegex(RuntimeError,'lost events'):trace('stop')
                        self.assertFalse(path.exists());self.assertIsNone(trace.receipt)
                    else:
                        trace('stop');self.assertEqual(trace.receipt['main_frame_category'],enabled)
                finally:trace.close()

    def test_paint_recording_is_explicit_correlated_and_preserves_caps(self):
        with tempfile.TemporaryDirectory() as root:
            for options in ({},{'paint':True,'main_frame':True},{'main_frame':True,'input_scrolling':True}):
                browser=self.browser()
                with self.subTest(options=options),self.assertRaisesRegex(AssertionError,'Paint recording requires'):
                    PipelineTrace(browser,lambda _:None,Path(root)/'invalid',paint_recording=True,**options)
                self.assertTrue(browser.closed)
                self.assertFalse((Path(root)/'invalid').exists())
            for enabled in (False,True):
                browser=self.browser()
                trace=PipelineTrace(browser,lambda _:None,Path(root)/str(enabled),
                    main_frame=True,paint=True,input_scrolling=True,paint_recording=enabled)
                with patch('pipeline_trace.read_trace_stream',return_value=b'\x0a\x00'):
                    trace('start')
                    config=browser.calls[0][1]['traceConfig']
                    self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','input.scrolling','benchmark','blink']+
                        (['devtools.timeline'] if enabled else []))
                    self.assertEqual(config['traceBufferSizeInKb'],16384)
                    self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
                    trace('stop')
                    self.assertEqual(trace.receipt['paint_recording_category'],enabled)
                trace.close();self.assertTrue(browser.closed)

    def test_cache_category_is_explicit_bounded_and_keeps_recording_guard(self):
        with tempfile.TemporaryDirectory() as root:
            browser=self.browser()
            with self.assertRaisesRegex(AssertionError,'Paint cache tracing requires'):
                PipelineTrace(browser,lambda _:None,Path(root)/'invalid',paint_cache=True)
            self.assertTrue(browser.closed);self.assertFalse(browser.calls)
            for enabled in (False,True):
                browser=self.browser(data=b'\x0a\x00',encoded=True)
                trace=PipelineTrace(browser,lambda _:None,Path(root)/str(enabled),main_frame=True,
                    paint=True,input_scrolling=True,paint_recording=True,paint_cache=enabled)
                try:
                    trace('start');trace('stop')
                    config=browser.calls[0][1]['traceConfig']
                    self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','input.scrolling','benchmark',
                        'blink','devtools.timeline']+(['disabled-by-default-pen.paint_cache'] if enabled else []))
                    self.assertEqual(config['traceBufferSizeInKb'],16384)
                    self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
                    self.assertEqual(trace.receipt['paint_cache_category'],enabled)
                finally:trace.close()

    def test_paint_trace_is_explicit_correlated_and_preserves_caps(self):
        with tempfile.TemporaryDirectory() as root:
            invalid=self.browser()
            with self.assertRaisesRegex(AssertionError,'main-frame correlation'):
                PipelineTrace(invalid,lambda _:None,Path(root)/'invalid',paint=True)
            self.assertEqual(invalid.closed,1)
            for paint in (False,True):
                browser=self.browser(data=b'\x0a\x01\x00',encoded=True)
                trace=PipelineTrace(browser,lambda _:None,Path(root)/str(paint),main_frame=True,paint=paint)
                try:
                    trace('start');trace('stop')
                    config=browser.calls[0][1]['traceConfig']
                    self.assertEqual(config['includedCategories'],['viz','graphics.pipeline','benchmark']+(['blink'] if paint else []))
                    self.assertEqual(config['traceBufferSizeInKb'],16384)
                    self.assertFalse(config['enableSampling']);self.assertFalse(config['enableSystrace'])
                    self.assertEqual(trace.receipt['paint_category'],paint)
                finally:trace.close()

    def test_failed_native_start_or_stop_still_ends_browser_tracing(self):
        for failure in ('start','stop'):
            with tempfile.TemporaryDirectory() as root:
                browser=self.browser()
                def native(operation):
                    if operation==failure:raise RuntimeError('native failure')
                trace=PipelineTrace(browser,native,Path(root)/'trace.json')
                with self.assertRaisesRegex(RuntimeError,'native failure'):
                    try:
                        trace('start');trace('stop')
                    finally:trace.close()
                self.assertEqual(browser.closed,1)
                self.assertEqual(sum(method=='Tracing.end' for method,_ in browser.calls),1)

    def test_format_mismatch_and_read_error_are_not_hidden_by_close_error(self):
        browser=self.browser()
        with self.assertRaisesRegex(RuntimeError,'stream format'):read_trace_stream(browser,expected_format='json')
        self.assertEqual(browser.calls[-1][0],'IO.close')
        browser=self.browser();original=browser.call
        def failing(method,params=None):
            if method=='IO.read':raise RuntimeError('read failed')
            if method=='IO.close':raise RuntimeError('close failed')
            return original(method,params)
        browser.call=failing
        with self.assertRaisesRegex(RuntimeError,'read failed'):read_trace_stream(browser)

    def test_late_completion_and_non_finishing_stream_have_bounded_cleanup(self):
        browser=self.browser();complete=browser.events.pop()
        class Socket:
            def recv(self):return json.dumps(complete)
        browser.socket=Socket()
        self.assertTrue(read_trace_stream(browser))
        browser=self.browser();original=browser.call
        def stalled(method,params=None):
            if method=='IO.read':return {'data':'','eof':False}
            return original(method,params)
        browser.call=stalled
        with patch('memory_trace.time.monotonic',side_effect=[0,0,0,31]):
            with self.assertRaisesRegex(TimeoutError,'export deadline'):read_trace_stream(browser)
        self.assertEqual(browser.calls[-1][0],'IO.close')


if __name__=='__main__': unittest.main()
