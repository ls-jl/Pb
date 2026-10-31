"""Run actual native factory/delegate regression executables and read-only metadata."""
import hashlib
import json
from pathlib import Path
import shlex
import subprocess


def run_capture_backend_checks(directory,adb,shell,remote,runtime,output,profile,evidence):
    project=Path(__file__).resolve().parents[2];q=shlex.quote
    checks=[];evidence['capture_backend_checks']=checks
    for name in ('pen_camera_discovery_tests','pen_camera_stream_tests','pen_recorder_frame_tests'):
        binary=(directory/name).resolve(strict=True)
        subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(binary)],cwd=project,check=True)
        digest=hashlib.sha256(binary.read_bytes()).hexdigest()
        adb('push',binary,remote+'/'+name);shell('chmod 700 '+q(remote+'/'+name))
        assert shell('sha256sum '+q(remote+'/'+name)).split()[0]==digest
        checks.append({'binary':name,'sha256':digest})
    shell('ln -s '+q(runtime+'/icudtl.dat')+' '+q(remote+'/icudtl.dat'))
    for name,filter_name in (('pen_camera_discovery_tests','CameraDiscovery.*'),
        ('pen_camera_stream_tests','CameraStream.*'),('pen_recorder_frame_tests','RecorderFrameAdapter.*'),
        ('pen_camera_discovery_tests','CameraMetadataHardware.ReadOnly')):
        extra=(' --query-device='+q(profile.camera)+' --pen-camera-current-format='+q(profile.camera)) if filter_name.startswith('CameraMetadata') else ''
        command='LD_LIBRARY_PATH='+q(runtime+'/lib')+' timeout 25 '+q(remote+'/'+name)+' --gtest_filter='+q(filter_name)+extra+'; echo NATIVE_TEST_STATUS:$?'
        result=shell(command)
        (output/(filter_name.replace('*','all')+'.log')).write_text(result)
        assert result.rstrip().endswith('NATIVE_TEST_STATUS:0') and '[  PASSED  ]' in result,result[-3000:]
        row={'filter':filter_name,'passed':True}
        if filter_name.startswith('CameraMetadata'):
            metadata=json.loads(next(line[len('PEN_CAMERA_METADATA '):] for line in result.splitlines() if line.startswith('PEN_CAMERA_METADATA ')))
            assert len(metadata)==1 and metadata[0]['device']==profile.camera and metadata[0]['formats'],metadata
            assert all((item['width'],item['height'])==profile.size for item in metadata[0]['formats']),metadata
            row['metadata']=metadata
        checks.append(row)
