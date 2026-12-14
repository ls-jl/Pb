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
"""Combine actual shared-output logs, PCM ownership and firmware volume routing."""
from native_media_checks import validate_audio_route

def validate_audio_mixer(log,media,volume,runtime,library_profile='bundled'):
    if library_profile=='firmware':
        assert 'Pen audio backend: firmware ALSA with firmware PCM plugins' in log
    assert 'Pen audio mixer: backend=ALSA single_output=1' in log
    assert 'Pen audio mixer: rate=48000 frames=960 channels=2' in log
    assert 'Pen audio mixer: joined_streams=2 shared_pcm=1' in log
    assert not any(error in log for error in ('PcmOpen:', 'Failed to open stream',
        'MixableOutputStream:', 'Audio service crashed', 'firmware ALSA binding unavailable')),'Audio output failed despite an active analyser'
    identities=[]
    for sample in media['samples']:
        assert sample['page']['audioMixerTrial'] and sample['page']['limitMs']==90000 and not sample['page'].get('finished')
        rows=sample['native']['audio_output']
        owners=[row for row in rows if row['playback_nodes']]
        assert len(owners)==1 and owners[0]['playback_fd_count']==1,'Expected one owned physical playback FD'
        assert validate_audio_route(owners,runtime,library_profile)==[owners[0]['pid']]
        identities.append((owners[0]['pid'],owners[0]['birth']))
        assert 'state: RUNNING' in sample['native']['alsa']
        assert sample['page']['audioRms']>.001
    assert identities and len(set(identities))==1,'Audio service restarted during playback'
    assert volume['restored'] and tuple(volume['before'])==tuple(volume['after'])==(0,0)
    assert len(volume['steps'])==2 and min(volume['steps'][0]['control_values'])>0
    assert tuple(volume['steps'][1]['control_values'])==(0,0)
    return {'shared_output_verified':True,'physical_pcm_fds':1,'audio_process':identities[0][0],
        'firmware_default_route_verified':True,'volume_restored':True,'acoustic_measurement':False}
