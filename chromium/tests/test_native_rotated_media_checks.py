# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Geometry fixture rejection, not physical-media acceptance."""
import ast
from pathlib import Path
import subprocess
import unittest
from unittest.mock import Mock
import native_rotated_media_checks as trial
from native_rotated_media_checks import (media_scanout_points,validate_cpu_output,validate_media_scanout,
    local_frame_evidence,hevc_scanout_points,validate_hevc_scanout)
from miniapp_rotation_trial import scanout_point


class RotatedMediaGeometry(unittest.TestCase):
    def test_actual_hevc_dispatch_preserves_the_selected_renderer(self):
        import miniapp_rotation_trial
        path=Path(miniapp_rotation_trial.__file__)
        main=next(node for node in ast.parse(path.read_text()).body if isinstance(node,ast.FunctionDef) and node.name=='main')
        check=next(node for node in main.body if isinstance(node,ast.FunctionDef) and node.name=='check')
        branch=next(node for node in check.body if isinstance(node,ast.If) and isinstance(node.test,ast.Attribute)
                    and node.test.attr=='hevc_mse_actions')
        call=next(node for node in ast.walk(branch) if isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
                  and node.func.id=='run_rotated_media_checks')
        self.assertEqual(ast.unparse(call.args[3]),'args.gpu_actions')
        for accelerated in (False,True):
            from types import SimpleNamespace
            values=dict(args=SimpleNamespace(gpu_actions=accelerated))
            self.assertIs(eval(compile(ast.Expression(call.args[3]),str(path),'eval'),values),accelerated)

    def test_hevc_barcode_centers_have_independent_known_panel_coordinates(self):
        frame=dict(width=1280,height=720)
        for values,first,last in (((960,266,44,270),(48,671),(48,583)),
                ((266,960,80,0),(3,448),(63,448)),
                ((568,1210,80,180),(560,718),(432,718)),
                ((1210,568,44,270),(53,1058),(53,849))):
            w,h,t,angle=values
            points,_=hevc_scanout_points(dict(width=w,height=h,toolbar=t,rotation=angle),frame)
            self.assertEqual(points[0],first);self.assertEqual(points[-1],last)
        points,_=hevc_scanout_points(dict(width=568,height=1210,toolbar=80,rotation=180),dict(width=640,height=360))
        self.assertEqual((points[0],points[-1]),((553,713),(297,713)))

    def test_actual_hevc_scanout_validator_rejects_stale_frames_and_stretch(self):
        class Image:
            def __init__(self,size,pixels):self.size=size;self.pixels=pixels
            def getpixel(self,point):return self.pixels.get(point,(255,255,255))
        frame=dict(width=1280,height=720);number=297
        for w,h,t in ((960,266,44),(266,960,80),(568,1210,80),(1210,568,44)):
            for angle in (0,90,180,270):
                current=dict(width=w,height=h,toolbar=t,rotation=angle)
                centers,outside=hevc_scanout_points(current,frame);pixels={outside:(32,33,36)}
                for i,(x,y) in enumerate(centers):
                    level=224 if number&(1<<i) else 19
                    for dx in (-1,0,1):
                        for dy in (-1,0,1):pixels[x+dx,y+dy]=(level,)*3
                size=(h,w) if angle in (90,270) else (w,h)
                self.assertTrue(validate_hevc_scanout(Image(size,pixels),current,frame,number)['verified'])
                with self.assertRaises(AssertionError):validate_hevc_scanout(Image(size,pixels),current,frame,number+1)
                with self.assertRaises(AssertionError):validate_hevc_scanout(Image((1,1),pixels),current,frame,number)
                bad=dict(pixels);bad[outside]=(240,32,48)
                with self.assertRaises(AssertionError):validate_hevc_scanout(Image(size,bad),current,frame,number)
                # Sampling at a stretched/cropped header position sees unrelated
                # content, not permission to accept a neighbouring frame ID.
                bad=dict(pixels)
                for dx in (-1,0,1):
                    for dy in (-1,0,1):bad[centers[0][0]+dx,centers[0][1]+dy]=(33,150,243)
                with self.assertRaises(AssertionError):validate_hevc_scanout(Image(size,bad),current,frame,number)

    def test_actual_sampler_uses_complete_native_device_evidence(self):
        path=Path(trial.__file__)
        outer=next(n for n in ast.parse(path.read_text()).body
            if isinstance(n,ast.FunctionDef) and n.name=='run_rotated_media_checks')
        sample=next(n for n in outer.body if isinstance(n,ast.FunctionDef) and n.name=='sample')
        fields=['S']+['0']*20;fields[19]='99'
        values={'cat /proc/123/maps':'1000-2000 r-xp 00000000 00:00 0 /owned/lib/libpen_mpp.so.1',
            'cat /proc/123/stat':'123 (gpu) '+' '.join(fields),
            'cat /proc/asound/card*/pcm*p/sub*/status 2>/dev/null || true':'closed'}
        reader=Mock(return_value={'mpp_fds':1,'fd_count':100})
        def resources(shell,runtime,fd_reader):
            snapshot=fd_reader('123','99',runtime+'/pen_browser')
            return {'gpu':{'pid':'123','birth':'99','descriptor_census':'complete',**snapshot}}
        namespace=dict(vars(trial),shell=values.__getitem__,runtime='/owned',
            sample_media_resources=resources,device_probe='/userdisk/pen-owned/proc-fds',snapshot_fds=reader)
        exec(compile(ast.Module(body=[sample],type_ignores=[]),str(path),'exec'),namespace)
        result=namespace['sample']()
        reader.assert_called_once_with(values.__getitem__,'/userdisk/pen-owned/proc-fds','123','99','/owned/pen_browser')
        self.assertEqual(result['gpu_decode'][0]['nodes'],['/dev/mpp_service'])
        self.assertEqual(result['resources']['gpu']['descriptor_census'],'complete')
        self.assertEqual(result['resources']['gpu']['fd_count'],100)
        reader.return_value={'mpp_fds':0,'fd_count':100}
        self.assertEqual(namespace['sample']()['gpu_decode'][0]['nodes'],[])
        reader.side_effect=subprocess.CalledProcessError(1,['redacted'])
        with self.assertRaises(subprocess.CalledProcessError):namespace['sample']()

    def test_texture_metadata_is_not_presented_as_original_nv12_evidence(self):
        frame={'format':'BGRX','coded':[1280,720],
            'visible':{'x':0,'y':0,'width':1280,'height':720},'timestamp':20000000}
        self.assertFalse(local_frame_evidence(None,frame,True)['raw_nv12_verified'])
        with self.assertRaises(AssertionError):local_frame_evidence(None,frame,False)
        for update in ({'format':'NV12'},{'coded':[640,360]},{'timestamp':20000001.5},
                       {'timestamp':20015000},{'timestamp':30000000}):
            with self.assertRaises(AssertionError):local_frame_evidence(None,{**frame,**update},True)

    def test_cpu_output_rejects_missing_or_mixed_initializer_fields(self):
        init='PenMppVideoDecoder initialized codec=H264 low_delay=1 output=shm cacheable_requested=1\n'
        self.assertEqual(validate_cpu_output(init*2)['initializations'],2)
        for log in ('',init.replace('shm','dmabuf'),init.replace('requested=1','requested=0'),
                    init+'PenMppVideoDecoder initialized codec=H264\n'):
            with self.assertRaises(AssertionError):validate_cpu_output(log)
        hevc=init.replace('H264','HEVC')
        self.assertEqual(validate_cpu_output(hevc,'hevc')['initializations'],1)
        for log in (init,hevc+init,hevc.replace('shm','dmabuf'),hevc.replace('requested=1','requested=0')):
            with self.assertRaises(AssertionError):validate_cpu_output(log,'hevc')

    def test_actual_scanout_validator_rejects_wrong_color_letterbox_and_dimensions(self):
        class Image:
            def __init__(self,size,pixels):self.size=size;self.pixels=pixels
            def getpixel(self,point):return self.pixels.get(point,(255,255,255))
        source=[33,150,243,255];video={'width':1280,'height':720}
        for width,height,toolbar in ((960,266,44),(266,960,80),(568,1210,80),(1210,568,44)):
            for angle in (0,90,180,270):
                current={'width':width,'height':height,'toolbar':toolbar,'rotation':angle}
                inside,outside=media_scanout_points(width,height,toolbar,1280,720)
                points={scanout_point(*p,width,height,angle):tuple(source[:3]) for p in inside}
                black=scanout_point(*outside,width,height,angle);points[black]=(32,33,36)
                size=(height,width) if angle in (90,270) else (width,height)
                self.assertTrue(validate_media_scanout(Image(size,points),current,video,source)['verified'])
                bad=dict(points);bad[black]=(33,150,243)
                with self.assertRaises(AssertionError):validate_media_scanout(Image(size,bad),current,video,source)
                bad=dict(points);bad[scanout_point(*inside[0],width,height,angle)]=(255,255,255)
                with self.assertRaises(AssertionError):validate_media_scanout(Image(size,bad),current,video,source)
                with self.assertRaises(AssertionError):validate_media_scanout(Image((1,1),points),current,video,source)

    def test_letterboxes_and_sample_points_stay_in_content_at_every_angle(self):
        for width, height, toolbar in ((960,266,44), (266,960,80),(568,1210,80),(1210,568,44)):
            for angle in (0,90,180,270):
                inside, outside = media_scanout_points(width,height,toolbar,1280,720)
                for x,y in inside + [outside]:
                    self.assertTrue(0 <= x < width and toolbar <= y < height)
                    sx,sy=scanout_point(x,y,width,height,angle)
                    sw,sh=(height,width) if angle in (90,270) else (width,height)
                    self.assertTrue(0 <= sx < sw and 0 <= sy < sh)
                self.assertEqual(outside[0] if width>height else outside[1],5 if width>height else toolbar+5)

    def test_invalid_geometry_cannot_claim_a_letterbox(self):
        for values in ((0,266,44,1280,720),(960,266,266,1280,720),
                       (960,266,44,0,720),(960,266,44,960,222)):
            with self.assertRaises(AssertionError):media_scanout_points(*values)


if __name__=='__main__':unittest.main()
