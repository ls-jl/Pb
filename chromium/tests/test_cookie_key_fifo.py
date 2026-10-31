"""Real filesystem/FIFO regression, not a mock of the native key reader."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[2]


def run(include,output):
    with tempfile.TemporaryDirectory(prefix='pen-cookie-fifo-') as directory:
        root=Path(directory);binary=root/'test'
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(include),
            str(PROJECT/'chromium/tests/cookie_key_fifo_test.cc'),'-o',str(binary)],check=True,timeout=30)
        result=subprocess.run([str(binary),directory],text=True,capture_output=True,timeout=8,
            env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    report=dict(kind='actual_cookie_key_fifo',source_sha256=hashlib.sha256((include/'pen_cookie_key.h').read_bytes()).hexdigest(),
        exit=result.returncode,stdout=result.stdout,stderr=result.stderr,limits='Actual key reader/FIFO/child deadline, not whole-browser or GPU acceptance.')
    if output:
        with output.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps(report,indent=2));return result.returncode


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--include',type=Path,default=PROJECT/'chromium/embedder');parser.add_argument('--output',type=Path)
    args=parser.parse_args();raise SystemExit(run(args.include,args.output))
