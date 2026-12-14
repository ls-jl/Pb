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
"""Container clock/hash rejection tests; real decoding is a device gate."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from mse_timeline import boxes,fragment_timeline,verified_timeline,_verified_timeline

def box(kind,payload):return struct.pack('>I4s',len(payload)+8,kind)+payload
def full(version,flags):return bytes([version])+flags.to_bytes(3,'big')
def fixture(escape=False,duplicate=False):
    mdhd=box(b'mdhd',full(0,0)+struct.pack('>IIII',0,0,90000,1080000))
    track=box(b'trak',box(b'mdia',mdhd));moov=box(b'moov',track*(2 if duplicate else 1))
    order=list(range(360))
    for start in range(1,358,3):order[start:start+3]=[start+2,start,start+1]
    payload=bytes(index%256 for index in range(360))
    tfhd=box(b'tfhd',full(0,0x20008)+struct.pack('>II',1,3000))
    tfdt=box(b'tfdt',full(1,0)+struct.pack('>Q',0))
    rows=b''.join(struct.pack('>Ii',1,(order[index]-index)*3000) for index in range(360))
    def moof(offset):
        trun=box(b'trun',full(1,0xa01)+struct.pack('>Ii',360,offset)+rows)
        return box(b'moof',box(b'traf',tfhd+tfdt+trun))
    fragment=moof(len(moof(0))+8+(100000 if escape else 0))
    return moov+fragment+box(b'mdat',payload)

class TimelineChecks(unittest.TestCase):
    def test_negative_cts_is_signed_and_no_clock_is_inferred_from_pixels(self):
        timeline=fragment_timeline(fixture())
        self.assertEqual(timeline['ffmpeg_dts_shift'],3000)
        self.assertEqual([row['pts'] for row in timeline['samples'][:4]],[0,9000,3000,6000])
        self.assertEqual(sorted(row['pts'] for row in timeline['samples']),list(range(0,1080000,3000)))

    def test_bad_boxes_tracks_and_mdat_boundaries_are_rejected(self):
        for raw in (b'bad',struct.pack('>I4s',999,b'moov'),struct.pack('>I4s',0,b'mdat')):
            with self.assertRaises(AssertionError):list(boxes(raw))
        for raw in (fixture(escape=True),fixture(duplicate=True),fixture()[:-1]):
            with self.assertRaises(AssertionError):fragment_timeline(raw)

    def test_every_packet_hash_and_constant_clock_shift_are_required(self):
        raw=fixture();timeline=fragment_timeline(raw)
        packets=[{'pts':row['pts']+3000,'dts':row['dts'],'size':str(row['size']),
            'data_hash':'SHA256:'+row['sha256']} for row in timeline['samples']]
        frames=[{'best_effort_timestamp':value} for value in sorted(row['pts'] for row in packets)]
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'sample.mp4';path.write_bytes(raw)
            digest=hashlib.sha256(raw).hexdigest()
            with patch('mse_timeline.subprocess.check_output',side_effect=[json.dumps({'packets':packets}),json.dumps({'frames':frames})]):
                checked=verified_timeline(str(path),digest)
            self.assertEqual(checked['presentation_us'][:3],[0,33333,66667])
            for field,value in (('pts',3001),('data_hash','SHA256:wrong')):
                _verified_timeline.cache_clear();bad=copy.deepcopy(packets);bad[0][field]=value
                with patch('mse_timeline.subprocess.check_output',return_value=json.dumps({'packets':bad})):
                    with self.assertRaises(AssertionError):verified_timeline(str(path),digest)
            path.write_bytes(raw+b'changed')
            with self.assertRaises(AssertionError):verified_timeline(str(path),digest)

if __name__=='__main__':unittest.main()
