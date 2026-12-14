# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock,patch
from native_resource_snapshot import decode_snapshot,read_snapshot,validate_calibration
from native_process_sample import sample_processes

PROJECT=Path(__file__).resolve().parents[2]
def fixture():
    return dict(version=1,atomic=False,complete=True,identity_passes=2,selection='caller-pid-list',
        runtime_hex=b'/userdisk/owned'.hex(),begin_ns=100,end_ns=200,clock_ticks=100,foreign=0,
        listed_pids=[10,11,12],system=dict(MemAvailable=300000,SwapFree=500000),processes=[dict(
            pid=pid,birth=str(pid+100),ticks=pid,state='S',role=role,
            memory_kb=dict(Pss=100,Rss=200,Swap=0,SwapPss=0)) for pid,role in ((10,'browser'),(11,'renderer'),(12,'weston'))])

class Tests(unittest.TestCase):
    def test_native_decoder_keeps_counters_and_marks_nonatomic_pid_selection(self):
        value=fixture();old=copy.deepcopy(value);result=decode_snapshot(json.dumps(value),'/userdisk/owned')
        self.assertEqual(result['pss_kb'],300);self.assertEqual(result['swap_pss_kb'],0)
        self.assertEqual(result['native_snapshot']['clock_ticks'],100)
        self.assertFalse(result['native_snapshot']['atomic']);self.assertEqual(value,old)

    def test_partial_wrong_identity_clock_duplicate_or_extra_data_is_refused(self):
        for fault in ('runtime','duration','pid_bool','duplicate','state','count','missing','counter','birth','extra','clock'):
            value=fixture()
            if fault=='runtime':value['runtime_hex']=b'/other'.hex()
            if fault=='duration':value['end_ns']=value['begin_ns']
            if fault=='pid_bool':value['listed_pids'][0]=True
            if fault=='duplicate':value['processes'][1]['pid']=10
            if fault=='state':value['processes'][0]['state']='T'
            if fault=='count':value['foreign']=1
            if fault=='missing':del value['processes'][0]['memory_kb']['Pss']
            if fault=='counter':value['processes'][0]['memory_kb']['Pss']=-1
            if fault=='birth':value['processes'][0]['birth']='0'
            if fault=='extra':value['processes'][0]['command']='must-not-appear'
            if fault=='clock':value['clock_ticks']=True
            with self.subTest(fault=fault),self.assertRaises(AssertionError):decode_snapshot(json.dumps(value),'/userdisk/owned')
        with self.assertRaises(AssertionError):decode_snapshot('{"version":1,"version":1}','/userdisk/owned')

    def test_actual_dispatch_uses_one_bounded_call_and_never_silent_shell_fallback(self):
        shell=Mock(return_value=json.dumps(fixture()))
        result=sample_processes(shell,'/userdisk/owned',native_probe='/userdisk/pen-owned/proc-resources')
        self.assertEqual(shell.call_count,1);self.assertIn('/bin/timeout -s KILL 3',shell.call_args.args[0])
        self.assertIn('$(pidof pen_browser weston browser-supervisor pen-vis-copy pen-alpha-reader)',shell.call_args.args[0])
        self.assertIn('native_snapshot',result);self.assertGreaterEqual(result['sampling_seconds'],0)
        shell.side_effect=subprocess.CalledProcessError(75,'redacted')
        with self.assertRaises(subprocess.CalledProcessError):sample_processes(shell,'/userdisk/owned',native_probe='/userdisk/pen-owned/proc-resources')
        self.assertEqual(shell.call_count,2)
        invalid=Mock()
        with self.assertRaises(AssertionError):read_snapshot(invalid,'/tmp/foreign','/userdisk/owned')
        invalid.assert_not_called()

    def test_quiescent_calibration_keeps_all_samples_and_refuses_churn_or_counter_disorder(self):
        samples=[dict(decode_snapshot(json.dumps(fixture()),'/userdisk/owned'),at=float(index+1)) for index in range(3)]
        for index,row in enumerate(samples):
            for process in row['processes'].values():process['ticks']+=index
        value=validate_calibration(*samples);self.assertTrue(value['identity_matched'])
        self.assertEqual(value['legacy'],samples[1])
        for fault in ('birth','role','ticks','memory','clock','infinite'):
            changed=copy.deepcopy(samples)
            if fault=='birth':changed[1]['processes']['10']['birth']='999'
            if fault=='role':changed[1]['processes']['10']['role']='other'
            if fault=='ticks':changed[1]['processes']['10']['ticks']=999
            if fault=='memory':changed[1]['pss_kb']+=100
            if fault=='clock':changed[1]['at']=0
            if fault=='infinite':changed[-1]['at']=float('inf')
            with self.subTest(fault=fault),self.assertRaises(AssertionError):validate_calibration(*changed)

    def test_real_c_faults_and_descriptor_cleanup_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);runtime=root/'runtime';proc=root/'proc';runtime.mkdir();proc.mkdir()
            (runtime/'pen_browser').write_bytes(b'identity-fixture')
            for pid in (42,43):(proc/str(pid)).mkdir()
            (proc/'42/exe').symlink_to(runtime/'pen_browser');(proc/'43/exe').symlink_to('/bin/sh')
            (proc/'meminfo').write_text('MemAvailable: 300000 kB\nSwapFree: 500000 kB\n')
            target=root/'unit'
            subprocess.run(['cc','-std=c11','-g','-O1','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-fsanitize=address,undefined','-Wall','-Wextra','-Werror',str(PROJECT/'chromium/tests/proc_resource_snapshot_test.c'),'-o',str(target)],check=True)
            subprocess.run([str(target),str(proc),str(runtime)],check=True,timeout=20)

    def test_real_linux_processes_match_kernel_counters_without_logging_arguments(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);runtime=root/'runtime';runtime.mkdir();probe=root/'probe'
            subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',
                str(PROJECT/'tools/diagnostics/pen_proc_resource_snapshot.c'),'-o',str(probe)],check=True)
            source=root/'actor.c';source.write_text('''#include <unistd.h>
#include <stdlib.h>
#include <string.h>
int main(int argc,char **argv){
  if(argc>1 && !strcmp(argv[1],"--flatten-title")){
    size_t capacity=(size_t)(argv[argc-1]+strlen(argv[argc-1])+1-argv[0]);
    char *title=calloc(capacity,1);if(!title)return 1;
    strcpy(title,argv[0]);for(int i=2;i<argc;++i){strcat(title," ");strcat(title,argv[i]);}
    memset(argv[0],0,capacity);strcpy(argv[0],title);free(title);
  }
  for(;;)pause();
}
''')
            subprocess.run(['cc',str(source),'-o',str(runtime/'pen_browser')],check=True)
            (runtime/'weston').write_bytes((runtime/'pen_browser').read_bytes());(runtime/'weston').chmod(0o700)
            children=[]
            try:
                for name,args in (('pen_browser',[]),('pen_browser',['--flatten-title','--type=renderer']),('weston',[])):
                    children.append(subprocess.Popen([str(runtime/name),*args,'https://private.invalid/SECRET'],stdin=subprocess.DEVNULL))
                run=subprocess.run([str(probe),str(runtime),*[str(c.pid) for c in children],str(os.getpid())],capture_output=True,text=True,check=True,timeout=5)
                self.assertNotIn('SECRET',run.stdout);self.assertNotIn('private.invalid',run.stdout)
                result=decode_snapshot(run.stdout,str(runtime));self.assertEqual(result['native_snapshot']['foreign'],1)
                for child in children:
                    row=result['processes'][str(child.pid)]
                    fields=(Path('/proc')/str(child.pid)/'stat').read_text().rsplit(')',1)[1].split()
                    self.assertEqual(row['birth'],fields[19]);self.assertLessEqual(row['ticks'],int(fields[11])+int(fields[12]))
                children[0].terminate();children[0].wait(timeout=3)
                failed=subprocess.run([str(probe),str(runtime),str(children[0].pid)],capture_output=True,text=True)
                self.assertNotEqual(failed.returncode,0);self.assertEqual(failed.stdout,'')
            finally:
                for child in children:
                    if child.poll() is None:child.terminate()
                    child.wait(timeout=3)

if __name__=='__main__':unittest.main()
