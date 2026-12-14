# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Opt-in Chromium pipeline trace paired with the native compositor timing ring."""
import hashlib
import math
import os
from memory_trace import read_trace_stream
from native_frame_trace import distribution

SHADER_TRACE_CATEGORY='disabled-by-default-skia.shaders'
FRAGMENT_TRACE_CATEGORY='disabled-by-default-blink.debug.layout'


def analyze_gpu_task_timings(rows,expected_ids):
    """Use upstream batch timestamps, not the later SwapBuffers call start."""
    expected={str(value) for value in expected_ids}
    assert expected and len(expected)==len(expected_ids)
    matched={}
    stages={name:[] for name in ('dependencies','runnable_wait','batch_before_swap','posted_to_swap')}
    for row in rows:
        identity=str(row['swap_trace_id'])
        if identity not in expected:continue
        assert identity not in matched,'Duplicate GPU task timing for selected frame'
        values=[row[key] for key in ('posted_ns','ready_ns','started_ns','swap_start_ns')]
        assert all(type(value) is int and value>0 for value in values),'Missing GPU task timing'
        assert values==sorted(values),'GPU task timing is not chronological'
        posted,ready,started,swap=values
        stages['dependencies'].append((ready-posted)/1e6)
        stages['runnable_wait'].append((started-ready)/1e6)
        stages['batch_before_swap'].append((swap-started)/1e6)
        stages['posted_to_swap'].append((swap-posted)/1e6)
        matched[identity]=row
    assert matched.keys()==expected,'GPU task timing does not cover the selected native frames'
    return {'frames':len(matched),'stages':{name:distribution(values) for name,values in stages.items()},
        'limits':['Dependency-ready does not mean hardware rendering is finished.',
            'Batch-start precedes MakeCurrent and earlier tasks in the batch; SwapBuffers call starts later.',
            'These intervals do not independently identify shader execution, OS scheduling or physical input.']}


class PipelineTrace:
    def __init__(self,browser,native,path,gpu_raster=False,input_scrolling=False,wayland=False,task_timing=False,main_frame=False,paint=False,paint_recording=False,paint_cache=False,shader_timing=False,paint_layer_window=False,paint_fragments=False,touch_input=False):
        try:
            assert path.parent.is_dir() and not path.exists() and not path.is_symlink()
            assert type(paint_recording) is bool,'Paint recording must be explicitly boolean'
            assert type(paint_cache) is bool and (not paint_cache or paint_recording), \
                'Paint cache tracing requires explicit native Paint recording'
            assert type(paint_layer_window) is bool and (not paint_layer_window or paint_cache), \
                'Paint layer window requires source-bound cache recording'
            assert type(paint_fragments) is bool and (not paint_fragments or paint_layer_window), \
                'Fragment tracing requires the source-bound short layer window'
            assert not paint or main_frame,'Paint tracing requires explicit main-frame correlation'
            assert not paint_recording or (paint and main_frame and input_scrolling), \
                'Paint recording requires the explicit trusted-scroll Paint diagnostic'
            assert type(shader_timing) is bool and (not shader_timing or
                (gpu_raster and task_timing and not any((main_frame,paint,paint_recording,paint_cache)))), \
                'Shader timing requires isolated explicit GPU commands and tasks'
            assert type(touch_input) is bool and (not touch_input or not any((gpu_raster,
                input_scrolling,wayland,task_timing,main_frame,paint,paint_recording,paint_cache,
                shader_timing,paint_layer_window,paint_fragments))), \
                'Touch input tracing requires an isolated short input window'
        except Exception:
            browser.close();raise
        self.browser=browser;self.native=native;self.path=path
        self.active=False;self.closed=False;self.receipt=None
        self.gpu_raster=gpu_raster
        self.input_scrolling=input_scrolling
        self.wayland=wayland
        self.task_timing=task_timing
        self.main_frame=main_frame
        self.paint=paint
        self.paint_recording=paint_recording
        self.paint_cache=paint_cache
        self.paint_layer_window=paint_layer_window
        self.paint_fragments=paint_fragments
        self.touch_input=touch_input
        self.fragment_category_registered=None
        self.end_issued=False;self.end_elapsed_ms=None;self.last_elapsed_ms=-1
        self.shader_timing=shader_timing
        self.shader_category_registered=None
        # Explicit toplevel tasks are considerably noisier than frame flows.
        self.buffer_kib=16384 if task_timing or main_frame else 8192

    def tick(self,elapsed_ms):
        if not (self.paint_layer_window or self.touch_input):return
        assert self.active and type(elapsed_ms) in (int,float) and math.isfinite(elapsed_ms)
        assert 0<=elapsed_ms<=11000 and elapsed_ms>=self.last_elapsed_ms,'Invalid or regressing trace window clock'
        self.last_elapsed_ms=elapsed_ms
        if not self.end_issued and elapsed_ms>=2000:
            assert elapsed_ms<=3000,'Short trace window missed its bounded stop'
            self.browser.call('Tracing.end');self.end_issued=True;self.end_elapsed_ms=elapsed_ms

    def __call__(self,operation):
        assert not self.closed and operation in ('start','stop','read')
        if operation=='start':
            assert not self.active and self.receipt is None
            if self.shader_timing or self.paint_fragments:
                categories=self.browser.call('Tracing.getCategories').get('categories')
                assert isinstance(categories,list),'Missing registered trace categories'
                if self.shader_timing:
                    assert SHADER_TRACE_CATEGORY in categories,'Upstream Skia shader trace category is unavailable'
                    self.shader_category_registered=True
                if self.paint_fragments:
                    assert FRAGMENT_TRACE_CATEGORY in categories,'Fragment trace category is unavailable'
                    self.fragment_category_registered=True
            self.browser.call('Tracing.start',{'transferMode':'ReturnAsStream','streamFormat':'proto',
                'traceConfig':{'recordMode':'recordUntilFull','traceBufferSizeInKb':self.buffer_kib,
                    'enableSampling':False,'enableSystrace':False,
                    'includedCategories':(['input','latencyInfo'] if self.touch_input else ['viz','graphics.pipeline'])+(['gpu'] if self.gpu_raster else [])+
                        (['input.scrolling'] if self.input_scrolling else [])+(['wayland'] if self.wayland else [])+
                        (['toplevel'] if self.task_timing else [])+(['benchmark'] if self.main_frame else [])+
                        (['blink'] if self.paint else [])+
                        (['devtools.timeline'] if self.paint_recording else [])+
                        (['disabled-by-default-pen.paint_cache'] if self.paint_cache else [])+
                        (['disabled-by-default-blink.debug'] if self.paint_layer_window else [])+
                        ([FRAGMENT_TRACE_CATEGORY] if self.paint_fragments else [])+
                        ([SHADER_TRACE_CATEGORY] if self.shader_timing else []),
                    'excludedCategories':['*']}})
            self.active=True
            return self.native('start')
        if operation=='read':
            assert self.receipt and not self.active
            return self.native('read')
        assert self.active
        result=self.native('stop')
        try:
            data=read_trace_stream(self.browser,expected_format='proto',end_issued=self.end_issued)
            if self.paint_layer_window:assert self.end_issued and self.end_elapsed_ms is not None,'Paint layer window was not observed'
            if self.touch_input:assert self.end_issued and self.end_elapsed_ms is not None,'Touch input window was not observed'
        finally:
            self.active=False
        assert len(data)>=2 and data[0]==10,'Missing Perfetto trace packets; parsing is host-only'
        fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as stream:stream.write(data)
        self.receipt={'file':self.path.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),
            'format':'proto','buffer_kib':self.buffer_kib,'data_loss':False,
            'gpu_raster_category':self.gpu_raster,
            'input_scrolling_category':self.input_scrolling,
            'touch_input_window_ms':2000 if self.touch_input else None,
            'wayland_category':self.wayland,
            'task_timing_category':self.task_timing,
            'main_frame_category':self.main_frame,
            'paint_category':self.paint,
            'paint_recording_category':self.paint_recording,
            'paint_cache_category':self.paint_cache,
            'paint_layer_window_ms':2000 if self.paint_layer_window else None,
            'paint_layer_category':'disabled-by-default-blink.debug' if self.paint_layer_window else None,
            'paint_fragment_category':FRAGMENT_TRACE_CATEGORY if self.paint_fragments else None,
            'paint_fragment_category_registered':self.fragment_category_registered,
            'end_requested_elapsed_ms':self.end_elapsed_ms,
            'shader_timing_category':self.shader_timing,
            'shader_category_registered':self.shader_category_registered,
            'shader_category_name':SHADER_TRACE_CATEGORY if self.shader_timing else None,
            'limits':['Explicit diagnostic overhead, not an untraced performance sample.',
                'No JS stack sampling, memory dump or Network response bodies.']}
        return result

    def close(self):
        if self.closed:return
        try:
            if self.active:
                try:
                    read_trace_stream(self.browser,limit=0,expected_format='proto',end_issued=self.end_issued)
                except Exception:pass  # Preserve the measurement error during teardown.
        finally:
            self.active=False;self.closed=True;self.browser.close()
