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
"""Independent raster oracles, actual fixture VM, and optional host GLES shaders.

VM WebGL calls are mocked lifecycle boundaries, NOT GPU acceptance. Host Mesa
shader compilation/rendering is NOT Orange/Y02 scanout or sustained-device proof.
No ADB, builds, dependency installation, or extra test driver is used.
"""
import copy
import ctypes as C
import ctypes.util
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import unittest

from native_gpu_frame_integrity import check_capture, decode, validate_page
from native_profile_geometry import ProfileGeometry


HERE = Path(__file__).parent
NONCE = (0x8123, 0xFEDC)


class Raster:
    """Real RGB(A) byte raster implementing the small PIL interface decode uses."""
    def __init__(self, size, data=None, mode='RGB'):
        self.size, self.mode = size, mode
        self.data = bytearray(data if data is not None else bytes(size[0] * size[1] * len(mode)))

    def getpixel(self, point):
        x, y = point
        assert 0 <= x < self.size[0] and 0 <= y < self.size[1]
        start = (y * self.size[0] + x) * len(self.mode)
        return tuple(self.data[start:start + len(self.mode)])

    def putpixel(self, point, value):
        x, y = point
        start = (y * self.size[0] + x) * len(self.mode)
        self.data[start:start + len(self.mode)] = bytes(value)


def oracle_scene(x, y, frame, nonce):
    # Deliberately independent of the decoder's helpers and shader source.
    a, b = nonce
    checker = (((x + ((frame + b) & 31)) >> 4) +
               ((y + ((frame + a) & 31)) >> 4)) & 1
    terms = (3*x + 5*y + 37*frame + a + 61*checker,
             7*x + 3*y + 53*frame + b + 29*checker,
             x + 11*y + 71*frame + a + b + 47*checker)
    return tuple(32 + term % 192 for term in terms)


def oracle(width, height, toolbar, frame=173, nonce=NONCE):
    image = Raster((width, height))
    for y in range(height):
        for x in range(width):
            image.putpixel((x, y), (19, 31, 47) if y < toolbar else
                           oracle_scene(x, y - toolbar, frame, nonce))
    payload = (nonce[0], nonce[1], frame,
               (3*nonce[0] + 5*nonce[1] + 7*frame + 0xA65C) & 65535,
               0xA65C, frame ^ 65535)
    encoded = sum(word << (index * 16) for index, word in enumerate(payload))
    origins = ((4, 4), (width-28, 4), (4, height-toolbar-20),
               (width-28, height-toolbar-20), ((width-24)//2, (height-toolbar-16)//2))
    for ox, oy in origins:
        for cell in range(96):
            value = (255,) * 3 if encoded & (1 << cell) else (0,) * 3
            for dy in range(2):
                for dx in range(2):
                    image.putpixel((ox + cell % 12 * 2 + dx,
                                    toolbar + oy + cell // 12 * 2 + dy), value)
    return image


def rotate(image, degrees):
    # Byte-row transpose, independent of scanout_point's coordinate formula.
    rows = [[image.getpixel((x, y)) for x in range(image.size[0])]
            for y in range(image.size[1])]
    for _ in range(degrees // 90):
        rows = list(zip(*rows[::-1]))
    output = Raster((len(rows[0]), len(rows)))
    output.data = bytearray(channel for row in rows for rgb in row for channel in rgb)
    return output


def page(frame=173, nonce=NONCE):
    return dict(token='one-page', url='http://127.0.0.1:49153/gpu-frame-integrity.html',
                nonceHi=nonce[0], nonceLo=nonce[1], builds=1, lost=0, restored=0,
                frames=frame, frameID=frame, width=960, height=222, dpr=1,
                renderer='Mali-G52', contextVersion=2, error='', finished=False,
                witnesses=0, witness=None)


class DecoderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geometry = ProfileGeometry(rotation=0)
        cls.image = oracle(960, 266, 44)

    def decode(self, image=None, geometry=None, nonce=NONCE, viewport=None):
        geometry = geometry or self.geometry
        return decode(image or self.image, geometry, nonce,
                      viewport or (geometry.width, geometry.height - geometry.toolbar))

    def test_both_measured_skus_landscape_portrait_all_four_rotations(self):
        for width, height in ((960, 266), (266, 960), (936, 280), (280, 936)):
            toolbar = 80 if width < height else 44
            logical = oracle(width, height, toolbar)
            for rotation in (0, 90, 180, 270):
                with self.subTest(size=(width, height), rotation=rotation):
                    geometry = ProfileGeometry(width, height, rotation)
                    result = self.decode(rotate(logical, rotation), geometry)
                    self.assertEqual((result['frame'], result['nonce']), (173, NONCE))
                    self.assertEqual(len(result['points']), 1945)
                    self.assertEqual(sum(p['kind'] == 'scene' for p in result['points']), 25)

    def test_serial_extremes_and_nonce_zero_max(self):
        for frame, nonce in ((1, (0, 0)), (32768, (65535, 65535)), (65535, (0, 65535))):
            result = self.decode(oracle(960, 266, 44, frame, nonce), nonce=nonce)
            self.assertEqual(result['frame'], frame)

    def test_each_marker_and_each_scene_probe_rejects_corruption(self):
        result = self.decode()
        probes = [p for p in result['points'] if p['kind'] == 'scene']
        # Black corruption in known white marker cells, and white at scene probes.
        for index in range(5):
            probe = next(p for p in result['points'][index*384:(index+1)*384] if p['rgb'] == (255,)*3)
            probes.append(probe)
        for probe in probes:
            bad = copy.deepcopy(self.image)
            bad.putpixel(probe['scanout'], (255,)*3 if probe['kind'] == 'scene' else (0,)*3)
            with self.subTest(probe=probe), self.assertRaises(AssertionError):
                self.decode(bad)

    def test_valid_but_mixed_serials_in_any_other_marker(self):
        other = oracle(960, 266, 44, 174)
        points = self.decode()['points']
        for index in range(1, 5):
            bad = copy.deepcopy(self.image)
            for p in points[index*384:(index+1)*384]:
                bad.putpixel(p['scanout'], other.getpixel(p['scanout']))
            with self.assertRaisesRegex(AssertionError, 'Mixed frame serials'):
                self.decode(bad)

    def test_nonce_checksum_magic_inverse_and_swapped_nonce(self):
        with self.assertRaisesRegex(AssertionError, 'Nonce'):
            self.decode(nonce=NONCE[::-1])
        for word, label in ((0, 'Nonce'), (1, 'Nonce'), (3, 'checksum'), (4, 'sentinel'), (5, 'inverse')):
            bad = copy.deepcopy(self.image)
            bit = word * 16
            for y in range(2):
                for x in range(2):
                    point = (4 + bit % 12 * 2 + x, 44 + 4 + bit // 12 * 2 + y)
                    bad.putpixel(point, tuple(255 - c for c in bad.getpixel(point)))
            with self.subTest(word=word), self.assertRaisesRegex(AssertionError, label):
                self.decode(bad)

    def test_scene_only_mixed_frame_and_channel_swap(self):
        for mode in ('mixed', 'swap'):
            bad = copy.deepcopy(self.image)
            for p in self.decode()['points']:
                if p['kind'] == 'scene':
                    x, y = p['viewport']
                    rgb = oracle_scene(x, y, 174, NONCE) if mode == 'mixed' else p['rgb'][::-1]
                    bad.putpixel(p['scanout'], rgb)
            with self.assertRaisesRegex(AssertionError, 'Scene'):
                self.decode(bad)

    def test_every_scene_probe_rejects_individual_adjacent_frame_pixels(self):
        for p in self.decode()['points']:
            if p['kind'] != 'scene':
                continue
            for frame in (172, 174):
                bad = copy.deepcopy(self.image)
                bad.putpixel(p['scanout'], oracle_scene(*p['viewport'], frame, NONCE))
                with self.subTest(point=p['viewport'], frame=frame), self.assertRaisesRegex(AssertionError, 'Scene'):
                    self.decode(bad)

    def test_white_fb_scaling_clipping_envelope_and_toolbar_errors(self):
        cases = [Raster((960, 266), bytes([255]) * (960*266*3)),
                 Raster((480, 960)), Raster((959, 266)), Raster((960, 265)),
                 Raster((961, 267))]
        scaled = copy.deepcopy(self.image)
        for p in self.decode()['points']:
            x, y = p['scanout']
            scaled.putpixel((x, y), self.image.getpixel((x//2*2, y//2*2)))
        cases.append(scaled)
        shifted = copy.deepcopy(self.image)
        for p in self.decode()['points']:
            x, y = p['scanout']
            shifted.putpixel((x, y), self.image.getpixel((x, y-1)))
        cases.append(shifted)
        for bad in cases:
            with self.subTest(size=bad.size), self.assertRaises(AssertionError):
                self.decode(bad)
        for viewport in ((960, 266), (959, 222), (960, 221), (True, 222)):
            with self.assertRaises(AssertionError):
                self.decode(viewport=viewport)
        with self.assertRaises(AssertionError):
            self.decode(geometry=ProfileGeometry(rotation=45))

    def test_tolerances_and_opaque_alpha(self):
        rgba = Raster(self.image.size, mode='RGBA')
        for y in range(266):
            for x in range(960):
                rgba.putpixel((x, y), self.image.getpixel((x, y)) + (255,))
        points = self.decode()['points']
        for p in points:
            tolerance = 4 if p['kind'] == 'marker' else 8
            rgba.putpixel(p['scanout'], tuple(v + tolerance if v < 128 else v - tolerance
                                           for v in p['rgb']) + (255,))
        self.decode(rgba)
        rgba.putpixel(points[-1]['scanout'], (100, 100, 100, 254))
        with self.assertRaisesRegex(AssertionError, 'Nonopaque'):
            self.decode(rgba)
        for kind, tolerance in (('marker', 5), ('scene', 9)):
            bad = copy.deepcopy(self.image)
            p = next(p for p in points if p['kind'] == kind)
            bad.putpixel(p['scanout'], tuple(v + tolerance if v < 128 else v - tolerance
                                           for v in p['rgb']))
            with self.assertRaises(AssertionError):
                self.decode(bad)

    def test_pillow_compatible_when_available(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('Pillow optional; byte-raster decoder coverage remains active')
        image = Image.frombytes('RGB', self.image.size, bytes(self.image.data))
        self.assertEqual(self.decode(image)['frame'], 173)

    def test_capture_brackets_and_replay(self):
        first = check_capture(self.image, self.geometry, page(170), page(175))
        second = check_capture(oracle(960, 266, 44, 178), self.geometry, page(176), page(180), first)
        self.assertEqual(second['frame'], 178)
        for before, after, previous in ((174, 180, None), (160, 172, None),
                                        (170, 175, first), (175, 170, None)):
            with self.subTest(before=before, after=after), self.assertRaises(AssertionError):
                check_capture(self.image, self.geometry, page(before), page(after), previous)
        with self.assertRaises(AssertionError):
            check_capture(self.image, self.geometry, page(), page(), dict(first, token='replacement'))

    def test_state_identity_mali_readback_and_lifecycle(self):
        initial = page()
        validate_page(initial, initial, (960, 222))
        changes = [dict(builds=2), dict(lost=1), dict(restored=1), dict(error='readback'),
                   dict(contextVersion=0), dict(renderer='llvmpipe'), dict(renderer=''),
                   dict(width=959), dict(height=221), dict(dpr=2), dict(frameID=172),
                   dict(frames=True), dict(frames=0), dict(token='reload'), dict(nonceHi=1),
                   dict(witnesses=2), dict(witness={}), dict(finished=True)]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_page(dict(initial, **change), initial, (960, 222))
        for key in initial:
            incomplete = dict(initial)
            del incomplete[key]
            with self.subTest(missing=key), self.assertRaises(AssertionError):
                validate_page(incomplete, initial, (960, 222))
        with self.assertRaisesRegex(AssertionError, 'readback witness'):
            validate_page(initial, initial, (960, 222), require_witness=True)
        valid = dict(initial, witnesses=1, witness=dict(frame=172, nonce=NONCE, checkedPixels=1945))
        validate_page(valid, initial, (960, 222), require_witness=True)
        for change in (dict(frame=174), dict(frame=True), dict(nonce=(1, 2)), dict(checkedPixels=25)):
            bad = dict(valid, witness=dict(valid['witness'], **change))
            with self.assertRaises(AssertionError):
                validate_page(bad, initial, (960, 222), require_witness=True)
        for bad in (initial, dict(valid, witness=dict(valid['witness'], frame=171))):
            with self.assertRaisesRegex(AssertionError, 'witness changed'):
                validate_page(bad, valid, (960, 222))


class Script(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside = False
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            assert not attrs
            self.inside = True
            self.scripts.append('')

    def handle_endtag(self, tag):
        if tag == 'script':
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.scripts[-1] += data


# Embedded to keep the requested three-file scope; run the actual script once per
# controlled context. The CPU readback oracle below is explicitly mocked GL IO.
VM_TEST = r"""
const assert=require('node:assert/strict'),vm=require('node:vm');
const source=require('node:fs').readFileSync(0,'utf8');
function load(version=2,fault=''){
  let id=0,contexts=0,reads=0,draws=0,programs=0,binding=null,frame=0,hi=0,lo=0;
  const jobs=new Map(),events=new Map(),shaders=[];
  const gl={};
  for(const [i,name] of ['VERTEX_SHADER','FRAGMENT_SHADER','HIGH_FLOAT','COMPILE_STATUS',
    'LINK_STATUS','ARRAY_BUFFER','STATIC_DRAW','FLOAT','DITHER','BLEND','DEPTH_TEST',
    'SCISSOR_TEST','TEXTURE_2D','TEXTURE_MIN_FILTER','TEXTURE_MAG_FILTER','NEAREST',
    'TEXTURE_WRAP_S','TEXTURE_WRAP_T','CLAMP_TO_EDGE','RGBA','UNSIGNED_BYTE',
    'FRAMEBUFFER','COLOR_ATTACHMENT0','TEXTURE_BINDING_2D','FRAMEBUFFER_COMPLETE',
    'TRIANGLES'].entries())gl[name]=i+1;
  gl.NO_ERROR=0;
  Object.assign(gl,{
    getExtension:()=>fault==='renderer'?null:{UNMASKED_RENDERER_WEBGL:999},
    getParameter:p=>p===999?'Mali-G52':{},
    getShaderPrecisionFormat:()=>({precision:fault==='precision'?10:23}),
    createShader:type=>({type}),shaderSource:(s,text)=>{s.source=text;shaders.push(s)},
    compileShader(){},getShaderParameter:()=>fault!=='compile',getShaderInfoLog:()=>'compile fault',
    createProgram:()=>({index:++programs}),attachShader(){},bindAttribLocation(){},linkProgram(){},
    getProgramParameter:()=>fault!=='link',getProgramInfoLog:()=>'link fault',
    getUniformLocation:(_p,name)=>name,createBuffer:()=>({}),bindBuffer(){},bufferData(){},
    enableVertexAttribArray(){},vertexAttribPointer(){},disable(){},createTexture:()=>({}),
    bindTexture(){},texParameteri(){},texImage2D(){},createFramebuffer:()=>({}),
    bindFramebuffer:(_target,value)=>{binding=value},framebufferTexture2D(){},
    checkFramebufferStatus:()=>fault==='fbo'?0:gl.FRAMEBUFFER_COMPLETE,
    viewport(){},useProgram(){},uniform2f(){},
    uniform3f:(_name,f,a,b)=>{frame=f;hi=a;lo=b},drawArrays(){++draws},
    getError:()=>fault==='draw'&&draws?1282:0,isContextLost:()=>fault==='isLost',
    readPixels(x,y,w,h,format,type,target){
      ++reads;assert.ok(binding);assert.equal(w,960);assert.equal(h,222);
      const f=fault==='stale'?frame-1:frame;
      const words=[hi,lo,f,(hi*3+lo*5+f*7+42588)%65536,42588,65535-f];
      const origins=[[4,4],[w-28,4],[4,h-20],[w-28,h-20],
        [Math.floor((w-24)/2),Math.floor((h-16)/2)]];
      for(let py=0;py<h;++py)for(let px=0;px<w;++px){
        const q=(Math.floor((px+(f+lo)%32)/16)+Math.floor((py+(f+hi)%32)/16))%2;
        let rgb=[32+(px*3+py*5+f*37+hi+q*61)%192,
          32+(px*7+py*3+f*53+lo+q*29)%192,32+(px+py*11+f*71+hi+lo+q*47)%192];
        for(const [ox,oy] of origins)if(px>=ox&&px<ox+24&&py>=oy&&py<oy+16){
          const bit=Math.floor((py-oy)/2)*12+Math.floor((px-ox)/2);
          rgb=Array(3).fill(((words[Math.floor(bit/16)]>>>bit%16)&1)*255);
        }
        target.set(fault==='pixels'?[255,255,255,255]:[...rgb,255],((h-1-py)*w+px)*4);
      }
    }
  });
  const canvas={getContext(name,options){
    ++contexts;assert.equal(options.alpha,false);assert.equal(options.antialias,false);
    return name==='webgl2'&&version===1||fault==='unavailable'?null:gl;
  },addEventListener:(name,fn)=>events.set(name,fn)};
  const context={document:{querySelector:()=>canvas},crypto:{randomUUID:()=>'one-page',
    getRandomValues:v=>{v.set([0x8123,0xfedc]);return v}},innerWidth:960,innerHeight:222,
    devicePixelRatio:fault==='dpr'?2:1,location:{href:'http://local/gpu-frame-integrity.html'},
    requestAnimationFrame:fn=>{jobs.set(++id,fn);return id},cancelAnimationFrame:id=>jobs.delete(id),
    addEventListener:(name,fn)=>events.set(name,fn),
    setTimeout:(fn,ms)=>{assert.equal(ms,90000);events.set('deadline',fn);return 100},
    clearTimeout:()=>events.delete('deadline')};
  context.window=context;
  vm.createContext(context);vm.runInContext(source,context,{timeout:1000});
  return {context,shaders,read:()=>JSON.parse(JSON.stringify(context.frameIntegrityResult())),
    tick(){const job=jobs.entries().next().value;if(job){jobs.delete(job[0]);job[1]()}},
    witness:()=>context.frameIntegrityWitness(),finish:()=>context.frameIntegrityFinish(),
    event:name=>events.get(name)({preventDefault(){}}),
    counts:()=>({contexts,reads,programs,jobs:jobs.size,draws})};
}
const compiled=[];
for(const version of [1,2]){
  const f=load(version);assert.equal(f.read().builds,1);assert.equal(f.read().contextVersion,version);
  assert.equal(f.read().frames,0);assert.equal(f.finish(),false);
  for(let i=0;i<30;++i)f.tick();
  assert.equal(f.read().frames,30);assert.equal(f.counts().reads,0);
  assert.equal(f.witness(),true);assert.equal(f.witness(),false);f.tick();
  assert.deepEqual(f.read().witness,{frame:31,nonce:[0x8123,0xfedc],checkedPixels:1945});
  assert.equal(f.witness(),false);for(let i=0;i<10;++i)f.tick();
  assert.equal(f.counts().reads,1);assert.equal(f.read().frames,41);
  assert.equal(f.finish(),true);f.tick();assert.equal(f.read().frames,41);
  assert.equal(f.read().finished,true);assert.equal(f.counts().jobs,0);
  assert.equal(f.counts().contexts,version===1?2:1);assert.equal(f.counts().programs,2);
  const leaked=f.context.frameIntegrityResult();leaked.witness.nonce[0]=0;
  assert.equal(f.read().witness.nonce[0],0x8123);
  compiled.push({version,vertex:f.shaders[0].source,scene:f.shaders[1].source,
    present:f.shaders[3].source});
}
for(const fault of ['compile','link','fbo','precision','unavailable','dpr','isLost','draw','pixels','stale']){
  const f=load(1,fault);f.witness();f.tick();
  assert.ok(f.read().error,fault);assert.equal(f.counts().jobs,0);
  assert.equal(f.finish(),false);assert.equal(f.witness(),false);
}
const missing=load(2,'renderer');missing.tick();assert.equal(missing.read().renderer,'');
const loss=load();loss.tick();loss.event('webglcontextlost');loss.event('webglcontextrestored');
assert.equal(loss.read().lost,1);assert.equal(loss.read().restored,1);
assert.equal(loss.read().builds,1);assert.equal(loss.counts().contexts,1);assert.equal(loss.counts().jobs,0);
for(const name of ['deadline','pagehide']){
  const f=load();f.tick();f.event(name);f.tick();assert.ok(f.read().error);assert.equal(f.read().frames,1);
}
for(const change of ['innerWidth','innerHeight','devicePixelRatio']){
  const f=load();f.context[change]++;f.tick();assert.match(f.read().error,/Viewport/);
}
const exhausted=load();vm.runInContext('state.frames=65535',exhausted.context);exhausted.tick();
assert.match(exhausted.read().error,/exhausted/);
process.stdout.write(JSON.stringify(compiled));
"""


class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parser = Script()
        parser.feed((HERE / 'fixtures/gpu-frame-integrity.html').read_text())
        assert len(parser.scripts) == 1 and not parser.inside
        cls.source = parser.scripts[0]

    def shaders(self):
        result = subprocess.run(['node', '-e', VM_TEST], input=self.source, text=True,
                                capture_output=True, timeout=15, check=True)
        return json.loads(result.stdout)

    def test_actual_fixture_lifecycle_webgl1_fallback_and_one_explicit_readback(self):
        self.assertEqual([s['version'] for s in self.shaders()], [1, 2])

    def test_actual_glsl_compiles_and_renders_against_independent_oracle(self):
        shaders = self.shaders()
        with HostGLES(self) as host:
            for shader in shaders:
                with self.subTest(version=shader['version']):
                    host.context(shader['version'])
                    host.program(shader['vertex'], shader['present'])
                    program = host.program(shader['vertex'], shader['scene'])
                    for frame, nonce in ((1, (0, 0)), (173, NONCE),
                                         (32768, (65535, 65535)), (65535, (0, 65535))):
                        image = host.render(program, frame, nonce)
                        result = decode(image, ProfileGeometry(960, 266, 0), nonce, (960, 222))
                        self.assertEqual(result['frame'], frame)
                        # Check the entire offscreen output, not merely decoder probes.
                        self.assertEqual(image.data, oracle(960, 266, 44, frame, nonce).data)
                    host.close_context()


class HostGLES:
    """Use installed surfaceless EGL only; missing host support is an explicit skip."""
    def __init__(self, test):
        self.test = test
        self.display = self.surface = self.ctx = None

    @staticmethod
    def bind(lib, name, result, *arguments):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, arguments
        return fn

    def __enter__(self):
        egl, gles = ctypes.util.find_library('EGL'), ctypes.util.find_library('GLESv2')
        if not egl or not gles:
            self.test.skipTest('Installed host EGL/GLES unavailable; no device GPU claim')
        self.egl, self.gl = C.CDLL(egl), C.CDLL(gles)
        ptr, integer, uint = C.c_void_p, C.c_int, C.c_uint
        self.bind(self.egl, 'eglGetProcAddress', ptr, C.c_char_p)
        get_display = self.egl.eglGetProcAddress(b'eglGetPlatformDisplayEXT')
        if not get_display:
            self.test.skipTest('Host surfaceless EGL unavailable')
        self.display = C.CFUNCTYPE(ptr, uint, ptr, C.POINTER(integer))(get_display)(0x31DD, None, None)
        self.bind(self.egl, 'eglInitialize', uint, ptr, ptr, ptr)
        if not self.display or not self.egl.eglInitialize(self.display, None, None):
            self.test.skipTest('Host surfaceless EGL initialization unavailable')
        self.bind(self.egl, 'eglBindAPI', uint, uint)(0x30A0)
        self.bind(self.egl, 'eglChooseConfig', uint, ptr, C.POINTER(integer), C.POINTER(ptr), integer,
                  C.POINTER(integer))
        self.bind(self.egl, 'eglCreatePbufferSurface', ptr, ptr, ptr, C.POINTER(integer))
        self.bind(self.egl, 'eglCreateContext', ptr, ptr, ptr, ptr, C.POINTER(integer))
        self.bind(self.egl, 'eglMakeCurrent', uint, ptr, ptr, ptr, ptr)
        self.bind(self.egl, 'eglDestroyContext', uint, ptr, ptr)
        self.bind(self.egl, 'eglDestroySurface', uint, ptr, ptr)
        self.bind(self.egl, 'eglTerminate', uint, ptr)
        functions = {
            'glCreateShader': (uint, uint), 'glShaderSource': (None, uint, integer, ptr, ptr),
            'glCompileShader': (None, uint), 'glGetShaderiv': (None, uint, uint, ptr),
            'glGetShaderInfoLog': (None, uint, integer, ptr, ptr),
            'glCreateProgram': (uint,), 'glAttachShader': (None, uint, uint),
            'glBindAttribLocation': (None, uint, uint, C.c_char_p), 'glLinkProgram': (None, uint),
            'glGetProgramiv': (None, uint, uint, ptr),
            'glGetProgramInfoLog': (None, uint, integer, ptr, ptr),
            'glDeleteShader': (None, uint), 'glUseProgram': (None, uint),
            'glGetUniformLocation': (integer, uint, C.c_char_p),
            'glUniform2f': (None, integer, C.c_float, C.c_float),
            'glUniform3f': (None, integer, C.c_float, C.c_float, C.c_float),
            'glGenBuffers': (None, integer, ptr), 'glBindBuffer': (None, uint, uint),
            'glBufferData': (None, uint, C.c_ssize_t, ptr, uint),
            'glEnableVertexAttribArray': (None, uint),
            'glVertexAttribPointer': (None, uint, integer, uint, C.c_ubyte, integer, ptr),
            'glViewport': (None, integer, integer, integer, integer), 'glDisable': (None, uint),
            'glDrawArrays': (None, uint, integer, integer),
            'glReadPixels': (None, integer, integer, integer, integer, uint, uint, ptr),
            'glGetError': (uint,)}
        for name, (result, *args) in functions.items():
            self.bind(self.gl, name, result, *args)
        return self

    def context(self, version):
        attrs = (C.c_int * 15)(0x3033, 1, 0x3040, 4 if version == 1 else 0x40,
                              0x3024, 8, 0x3023, 8, 0x3022, 8, 0x3021, 8, 0x3038)
        config, count = C.c_void_p(), C.c_int()
        if not self.egl.eglChooseConfig(self.display, attrs, C.byref(config), 1, C.byref(count)) or not count.value:
            self.test.skipTest('Host EGL config unavailable for ES ' + str(version))
        size = (C.c_int * 5)(0x3057, 960, 0x3056, 222, 0x3038)
        self.surface = self.egl.eglCreatePbufferSurface(self.display, config, size)
        self.ctx = self.egl.eglCreateContext(self.display, config, None,
                                           (C.c_int * 3)(0x3098, 2 if version == 1 else 3, 0x3038))
        self.test.assertTrue(self.surface and self.ctx, 'Host EGL context creation failed')
        self.test.assertTrue(self.egl.eglMakeCurrent(self.display, self.surface, self.surface, self.ctx))

    def program(self, vertex, fragment):
        gl = self.gl
        program = gl.glCreateProgram()
        for kind, source in ((0x8B31, vertex), (0x8B30, fragment)):
            shader = gl.glCreateShader(kind)
            data = C.c_char_p(source.encode())
            gl.glShaderSource(shader, 1, C.byref(data), None)
            gl.glCompileShader(shader)
            ok, log = C.c_int(), C.create_string_buffer(8192)
            gl.glGetShaderiv(shader, 0x8B81, C.byref(ok))
            gl.glGetShaderInfoLog(shader, len(log), None, log)
            self.test.assertTrue(ok.value, log.value.decode())
            gl.glAttachShader(program, shader)
            gl.glDeleteShader(shader)
        gl.glBindAttribLocation(program, 0, b'p')
        gl.glLinkProgram(program)
        ok, log = C.c_int(), C.create_string_buffer(8192)
        gl.glGetProgramiv(program, 0x8B82, C.byref(ok))
        gl.glGetProgramInfoLog(program, len(log), None, log)
        self.test.assertTrue(ok.value, log.value.decode())
        return program

    def render(self, program, frame, nonce):
        gl = self.gl
        gl.glUseProgram(program)
        buffer = C.c_uint()
        vertices = (C.c_float * 6)(-1, -1, 3, -1, -1, 3)
        gl.glGenBuffers(1, C.byref(buffer))
        gl.glBindBuffer(0x8892, buffer)
        gl.glBufferData(0x8892, C.sizeof(vertices), vertices, 0x88E4)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, 0x1406, 0, 0, None)
        gl.glDisable(0x0BD0)
        gl.glViewport(0, 0, 960, 222)
        gl.glUniform2f(gl.glGetUniformLocation(program, b'u_size'), 960, 222)
        gl.glUniform3f(gl.glGetUniformLocation(program, b'u_serial'), frame, *nonce)
        gl.glDrawArrays(4, 0, 3)
        pixels = (C.c_ubyte * (960*222*4))()
        gl.glReadPixels(0, 0, 960, 222, 0x1908, 0x1401, pixels)
        self.test.assertEqual(gl.glGetError(), 0, 'Host shader draw/readback failed')
        image = Raster((960, 266), bytes([19, 31, 47]) * (960*44))
        for y in range(221, -1, -1):
            row = bytes(pixels[y*960*4:(y+1)*960*4])
            self.test.assertEqual(row[3::4], bytes([255]) * 960)
            image.data.extend(channel for index, channel in enumerate(row) if index % 4 != 3)
        return image

    def close_context(self):
        self.egl.eglMakeCurrent(self.display, None, None, None)
        if self.ctx:
            self.egl.eglDestroyContext(self.display, self.ctx)
            self.ctx = None
        if self.surface:
            self.egl.eglDestroySurface(self.display, self.surface)
            self.surface = None

    def __exit__(self, *_):
        self.close_context()
        self.egl.eglTerminate(self.display)


if __name__ == '__main__':
    unittest.main()
