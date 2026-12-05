#!/usr/bin/env python3
"""Exercise the real guard's EOF, busy lease and borrowed-reporting paths."""
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory(prefix='pen-sensor-') as root:
    root = Path(root)
    report, axis, lock = (root / name for name in ('report', 'axis', 'lock'))
    axis.write_text('x=12;y=-1010;z=20\n')
    for initial in ('0', '1'):
        report.write_text(initial)
        parent, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        parent.settimeout(3)
        process = subprocess.Popen([sys.argv[1], report, axis, lock], stdin=subprocess.PIPE, stdout=child)
        child.close()
        assert len(parent.recv(1024)) == 24
        assert report.read_text() == '1'
        error_parent,error_child=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        error_parent.settimeout(3)
        busy = subprocess.run([sys.argv[1], report, axis, lock], stdin=subprocess.DEVNULL, stdout=error_child)
        error_child.close()
        assert busy.returncode == 3
        assert struct.unpack('<3iIQ',error_parent.recv(24))[3]==0x80000002
        error_parent.close()
        process.stdin.close()
        assert process.wait(timeout=3) == 0
        assert report.read_text() == initial
        parent.close()
    for initial in ('0','1'):
        report.write_text(initial);axis.write_text('unreadable sample\n')
        parent,child=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET);parent.settimeout(3)
        process=subprocess.Popen([sys.argv[1],report,axis,lock],stdin=subprocess.PIPE,stdout=child)
        child.close()
        assert struct.unpack('<3iIQ',parent.recv(24))[3]==0x80000004
        assert process.wait(timeout=3)==5 and report.read_text()==initial
        process.stdin.close();parent.close()
print('orientation guard: sampling, exclusive Camera-compatible lease and EOF restoration passed')
