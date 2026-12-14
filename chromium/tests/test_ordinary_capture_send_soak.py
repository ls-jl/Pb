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
"""Actual independent soak/release validators and loop; hardware IO is mocked."""
import copy
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import ordinary_capture_send_soak as probe


def resource(active=True):
    detail=dict(version=2,pid=44,birth='100',complete=True,atomic=False,fd_count=80,
        named_dma_buf_fds=2,mpp_fds=int(active),retries=0,duration_ns=1000000,consistent_passes=2,
        dma_objects=[dict(fd=10+i,device='1',inode=str(100+i),bytes=4096) for i in range(2)])
    return dict(pss_kb=300000,swap_pss_kb=0,system=dict(MemAvailable=300000),
        processes={pid:dict(role=role,birth=birth) for pid,role,birth in (
            ('42','browser','1'),('45','renderer','1'),('41','supervisor','1'),('46','weston','1'),('44','gpu','100'),
            ('50','utility','1'),('51','utility','1'))},
        gpu=dict(pid='44',birth='100',fd_count=80,named_dma_buf_fds=2,mpp_fds=int(active),
            descriptor_method='native-proc-v1',descriptor_census='complete',dma_object_snapshot=detail))


def state(role,at,ordinal):
    tracks=[dict(id='a',kind='audio'),dict(id='v',kind='video')]
    return dict(role=role,gpuLossTrial=True,gpuSoakSeconds=900,captureSource=True,trusted=True,
        started=True,finished=False,error='',connection='connected',remoteConnection='connected',
        rtcIdentity=dict(document='12345678-1234-1234-1234-123456789abc',pairs=1,offers=1,
            sourceTracks=tracks if role=='sender' else [],remoteTracks=tracks if role=='receiver' else []),
        captureTracks=[dict(kind=k,state='live') for k in ('audio','video')],
        videoCodec='video/H264',videoEncoder='PenMppVideoEncoder',powerEfficientEncoder=True,
        sentWidth=640,sentHeight=480,encoded=1000+int(at*15),decoded=1000+int(at*15),
        advancingFrames=1000+int(at*15),decodedAudioFrames=48000+int(at*48000),audioPackets=200+int(at*50),
        sent=ordinal,received=ordinal,echoed=ordinal)


def sample(at,ordinal):
    return dict(at=at,ordinal=ordinal,sender=state('sender',at,ordinal),receiver=state('receiver',at,ordinal),resources=resource())


class IndependentSoak(unittest.TestCase):
    def samples(self):return [sample(i*5,i+10) for i in range(181)]

    def test_full_window_is_real_progress_not_an_early_or_slow_prefix(self):
        rows=self.samples();summary=probe.summarize(rows,complete=True)
        self.assertEqual(summary['seconds'],900);self.assertEqual(summary['decoded_fps'],15)
        with self.assertRaises(AssertionError):probe.summarize(rows[:-1],complete=True)
        for fault in ('gap','encoded','echo','software','peer','mpp','memory','headroom','gpu','fps','fd-floor'):
            rows=self.samples();row=rows[8]
            if fault=='gap':row['at']+=11
            elif fault=='encoded':row['sender']['encoded']=rows[7]['sender']['encoded']
            elif fault=='echo':row['receiver']['echoed']-=1
            elif fault=='software':row['sender']['videoEncoder']='OpenH264'
            elif fault=='peer':row['sender']['rtcIdentity']['document']='a'*36
            elif fault=='mpp':row['resources']['gpu']['mpp_fds']=0
            elif fault=='memory':row['resources']['swap_pss_kb']=640*1024
            elif fault=='headroom':row['resources']['system']['MemAvailable']=79*1024
            elif fault=='gpu':row['resources']['processes']['44']['birth']='101'
            elif fault=='fps':
                for r in rows:r['receiver']['decoded']=1000+int(r['at']*13)
            else:
                for r in rows[8:]:
                    r['resources']['gpu']['fd_count']+=9
                    r['resources']['gpu']['dma_object_snapshot']['fd_count']+=9
            with self.subTest(fault=fault),self.assertRaises(AssertionError):probe.summarize(rows,complete=True)

    def test_release_is_same_new_gpu_not_old_precrash_owner_or_unreadable_zero(self):
        rows=self.samples();released=[dict(resources=resource(False)) for _ in range(3)]
        self.assertTrue(probe.validate_release(rows,released)['verified'])
        for fault in ('mpp','gpu','new-export','incomplete','memory'):
            values=copy.deepcopy(released);r=values[0]['resources']
            if fault=='mpp':r['gpu']['mpp_fds']=1
            elif fault=='gpu':r['processes']['44']['birth']='101'
            elif fault=='new-export':r['gpu']['dma_object_snapshot']['dma_objects'][0]['inode']='999'
            elif fault=='incomplete':r['gpu']['dma_object_snapshot']['complete']=False
            else:r['pss_kb']+=32*1024+1
            with self.subTest(fault=fault),self.assertRaises(AssertionError):probe.validate_release(rows,values)

    def test_actual_loop_requires_900_seconds_and_then_native_source_release(self):
        clock=[0.];ordinal=[9];active=[True]
        soak=probe.PostFaultSoak(None,'/work','/runtime',object(),'/probe',
            clock=lambda:clock[0],sleep=lambda n:clock.__setitem__(0,clock[0]+n))
        soak.resources=lambda:resource(active[0])
        def ping(expected):ordinal[0]+=1;self.assertEqual(expected,ordinal[0]);return expected
        peer=SimpleNamespace(ping=ping,observe=lambda:state('receiver',clock[0],ordinal[0]),verify=lambda n:{'ordinal':n})
        fault=dict(verified=True,crash_requests=1,camera_before={'pid':'50','birth':'1'},audio_before={'pid':'51','birth':'1'},
            gpu_after={'scope':{'processes':[dict(role='gpu',pid=44,birth='100')]}})
        result={}
        with patch('builtins.print'):
            soak.run(lambda:state('sender',clock[0],ordinal[0]),peer,result,fault)
        self.assertFalse(result['completed']);self.assertTrue(result['summary']['continuous_window_complete'])
        active[0]=False
        with patch.object(probe,'capture_sources_idle',return_value=True),patch.object(probe,'read_encoder_sessions',return_value=''):
            soak.release(result)
        self.assertTrue(result['completed']);self.assertEqual(len(result['released']),3)

    def test_outer_counts_cannot_disagree_with_native_census(self):
        for key in ('fd_count','named_dma_buf_fds','mpp_fds'):
            row=sample(0,10);row['resources']['gpu'][key]+=1
            with self.subTest(key=key),self.assertRaisesRegex(AssertionError,'Resource totals differ'):
                probe.resource_fields(row)


if __name__=='__main__':unittest.main()
