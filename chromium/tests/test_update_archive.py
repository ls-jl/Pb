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
"""Real ZIP fixtures against actual verifier policy, with explicit host adapters.

The adapter uses Chromium's pinned minizip/JsonCpp plus OpenSSL, not a second
implementation of archive policy. check_update_chromium_syntax.py separately
checks the production base/ZipReader branch. No device or build-tree writes.
"""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import tempfile
import warnings
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_UPDATE_TEST_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
PREFIX = 'assets/browser-runtime/'
RUNTIME = PREFIX+'runtime-manifest.json'
CONTRACT = 'assets/browser-launch-contract.json'
JSAPI = 'libs/libjsapi_browser_12345.so'
BUILD = 'assets/browser-jsapi-build.json'
APP = 'assets/browser-app.json'
UPLOAD = 'assets/browser-log-upload.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raw(value):
    return json.dumps(value, separators=(',', ':')).encode()


def elf(machine=183, elf_type=3):
    data = bytearray(64)
    data[:7] = b'\x7fELF\x02\x01\x01'
    struct.pack_into('<HHI', data, 16, elf_type, machine, 1)
    return bytes(data)


def fixture():
    entries = {PREFIX+name: elf() for name in ('pen_browser', 'pen_state', 'pen-update-verify', 'browser-supervisor', 'libexec/browser-spawn')}
    entries.update({JSAPI: elf(), 'assets/text.txt': b'CRC fixture payload',
        APP: raw(dict(schema_version=1, appid='8001237796221269', version='1.2.3')),
        'manifest.json': raw(dict(appid='8001237796221269', version='1.2.3', props=dict(
            browser_engine='chromium', browser_keyboard_renderer='chromium', browser_input_enabled=True,
            browser_diagnostics=False, browser_diagnostic_capture=False, browser_diagnostic_timeout_seconds=0,
            browser_test_url='', browser_gpu_startup_override=''))),
        BUILD: raw(dict(schema=2, sha256=sha(elf()), source_inputs={'jsapi/source.cc': 'a'*64}))})
    runtime = dict(engine='pen_browser', launcher='native_supervisor',
        unstripped_content_sha256='b'*64, engine_build=dict(kind='completed_engine_build_v1',
            engine='pen_browser', outputs={'pen_browser':'b'*64, 'pen_state':'c'*64, 'pen-update-verify':'d'*64}))
    return seal(entries, runtime)


def seal(entries, runtime=None):
    if runtime is None:
        runtime = json.loads(entries[RUNTIME])
    runtime['files'] = [dict(path=name[len(PREFIX):], bytes=len(data), sha256=sha(data))
        for name, data in entries.items() if name.startswith(PREFIX) and name != RUNTIME]
    entries[RUNTIME] = raw(runtime)
    contract = dict(version='chromium-standalone-v3', jsapi_sha256=sha(entries[JSAPI]),
        jsapi_build_sha256=sha(entries[BUILD]), runtime_manifest_sha256=sha(entries[RUNTIME]),
        source_inputs={'chromium/embedder/pen_main.cc': 'a'*64, 'jsapi/source.cc': 'a'*64},
        package_assets={name: sha(entries[name]) for name in (APP, UPLOAD) if name in entries})
    entries[CONTRACT] = raw(contract)
    return entries


def change(entries, name, mutate, reseal=True):
    value = json.loads(entries[name])
    mutate(value)
    entries[name] = raw(value)
    if reseal and name != CONTRACT:
        # Preserve intentionally malformed runtime inventory when testing it.
        if name == RUNTIME:
            contract = json.loads(entries[CONTRACT])
            contract['runtime_manifest_sha256'] = sha(entries[RUNTIME])
            entries[CONTRACT] = raw(contract)
        else:
            seal(entries)


def build(directory):
    binary = directory/'verify'
    sanitizer = ['-fsanitize=address,undefined', '-fno-pie', '-g', '-O1']
    minizip = SOURCE/'third_party/zlib/contrib/minizip'
    objects = []
    for name in ['unzip', 'ioapi']:
        obj = directory/(name+'.o')
        subprocess.run(['cc', *sanitizer, '-DNOCRYPT', '-I'+str(SOURCE), '-c', str(minizip/(name+'.c')),
            '-o', str(obj)], check=True, timeout=90)
        objects.append(str(obj))
    jsoncpp = SOURCE/'third_party/jsoncpp/source'
    subprocess.run(['c++', '-std=c++20', *sanitizer, '-no-pie', '-DPEN_UPDATE_ARCHIVE_HOST_TEST',
        '-I'+str(ROOT/'chromium/tests/update_host'), '-I'+str(ROOT/'chromium/tests'),
        '-I'+str(ROOT/'chromium/embedder'), '-I'+str(SOURCE), '-I'+str(jsoncpp/'include'),
        str(ROOT/'chromium/embedder/pen_update_model.cc'), str(ROOT/'chromium/embedder/pen_update_archive.cc'),
        str(ROOT/'chromium/tests/update_archive_driver.cc'),
        *[str(jsoncpp/'src/lib_json'/name) for name in ['json_reader.cpp', 'json_value.cpp', 'json_writer.cpp']],
        *objects, '-lz', '-lcrypto', '-o', str(binary)], check=True, timeout=180)
    return binary


def run():
    with tempfile.TemporaryDirectory(prefix='pen-update-archive-') as temporary:
        directory = Path(temporary)
        binary = build(directory)
        archive = directory/'candidate.amr'
        count = 0

        def check(entries, expected=0, attrs=None, mode='', patch=None, compression=zipfile.ZIP_DEFLATED):
            nonlocal count
            items = entries.items() if isinstance(entries, dict) else entries
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                with zipfile.ZipFile(archive, 'w', compression=compression) as package:
                    for name, data in items:
                        info = zipfile.ZipInfo(name)
                        info.create_system = 3
                        info.compress_type = compression
                        info.external_attr = ((attrs or {}).get(name, stat.S_IFREG | 0o755)) << 16
                        package.writestr(info, data)
            if patch:
                archive.write_bytes(patch(archive.read_bytes()))
            result = subprocess.run([str(binary), str(archive), mode], capture_output=True, text=True,
                timeout=20, env=dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',
                                    UBSAN_OPTIONS='halt_on_error=1'))
            assert result.returncode in (0, 1), result.stderr
            fields = result.stdout.strip().split()
            assert fields and int(fields[0]) == expected, (expected, result.stdout, result.stderr)
            if expected == 0:
                assert fields[1] == sha(archive.read_bytes())
                assert fields[2:5] == [str(archive.stat().st_size), '8001237796221269', '1.2.3']
                assert int(fields[5]) == len(entries)
            count += 1

        check(fixture())
        check(fixture(), compression=zipfile.ZIP_STORED)
        def descriptors(_):
            class ForwardOnly(io.BytesIO):
                def seek(self, *args):
                    raise OSError('forward-only ZIP fixture')
            stream = ForwardOnly()
            with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as package:
                for name, data in fixture().items():
                    package.writestr(name, data)
            return stream.getvalue()
        check(fixture(), patch=descriptors)
        check(fixture(), 3, patch=lambda data: descriptors(data).replace(
            b'PK\x07\x08', b'PK\x07\x09', 1))
        check(fixture(), 1, mode='cancel')
        check(fixture(), 6, mode='limit')
        for name in ['../escape', '/absolute', 'a/../escape', 'a//b', 'a/./b', 'a\\b', 'a%2fb', 'C:drive', 'nonascii-\u00e9']:
            entries = fixture(); entries[name] = b'bad'
            check(entries, 4)
        entries = fixture(); entries['link'] = b'/etc/passwd'
        check(entries, 4, attrs={'link': stat.S_IFLNK | 0o777})
        entries = fixture(); entries['fifo'] = b''
        check(entries, 4, attrs={'fifo': stat.S_IFIFO | 0o600})
        entries = fixture(); entries['setuid'] = b'bad'
        check(entries, 4, attrs={'setuid': stat.S_IFREG | 0o4755})
        entries = fixture(); entries['parent'] = b'file'; entries['parent/child'] = b'bad'
        check(entries, 4)
        check([*fixture().items(), ('manifest.json', b'{}')], 5)
        entries = fixture(); entries['nulXpath'] = b'nul'
        check(entries, 4, patch=lambda data: data.replace(b'nulXpath', b'nul\0path'))
        for value in ['8001779591038449', '8001779591038450', 8001237796221269]:
            entries = fixture(); change(entries, 'manifest.json', lambda v: v.update(appid=value)); check(entries, 9)
        for value in ['1.2.4', 'v1.2.3', '1.2.3.0', '01.2.3', '4294967296.2.3']:
            entries = fixture(); change(entries, 'manifest.json', lambda v: v.update(version=value)); check(entries, 9)
        for name, value in [('browser_input_enabled', False), ('browser_diagnostics', True),
                ('browser_diagnostic_capture', True), ('browser_diagnostic_timeout_seconds', False),
                ('browser_diagnostic_timeout_seconds', 30), ('browser_test_url', 'https://secret.invalid'),
                ('browser_gpu_startup_override', 'off'), ('browser_update_install_trial', '1.2.4')]:
            entries = fixture(); change(entries, 'manifest.json', lambda v: v['props'].update({name: value})); check(entries, 10)
        for name in [CONTRACT, RUNTIME, BUILD, APP]:
            entries = fixture(); del entries[name]; check(entries, 8)
        entries = fixture()
        entries['manifest.json'] = entries['manifest.json'].replace(b'"version":"1.2.3"', b'"version":"old","versi\\u006fn":"1.2.3"')
        check(entries, 8)
        entries = fixture(); change(entries, 'manifest.json', lambda v: v.update(nested=[{'browser_import_wpe_data': False}]))
        check(entries, 8)
        for name in ['content_shell', 'lib/libWPEBackend.so', 'lib/libwebkit2gtk.so', 'wpe/runtime', 'other/pen_browser']:
            entries = fixture(); entries[PREFIX+name] = elf(); seal(entries); check(entries, 11)
        entries=fixture();entries[PREFIX+'generated-code-cache-policy']=b'profile-v1\n';seal(entries);check(entries,11)
        for value in ('profile-v1',False,{},42):
            entries=fixture();change(entries,RUNTIME,lambda v:v.update(generated_code_cache_trial=value));check(entries,11)
        entries=fixture();change(entries,RUNTIME,lambda v:v.update(generated_code_cache_trial=None));check(entries)
        for marker in ('gpu-upload-reclaim-policy', 'GPU-UPLOAD-RECLAIM-POLICY'):
            entries=fixture();entries[PREFIX+marker]=b'completed-tokens-v1\n';seal(entries);check(entries,11)
        for value in ('completed-tokens-v1',False,{},42):
            entries=fixture();change(entries,RUNTIME,lambda v:v.update(gpu_upload_reclaim_trial=value));check(entries,11)
        entries=fixture();change(entries,RUNTIME,lambda v:v.update(gpu_upload_reclaim_trial=None));check(entries)
        entries = fixture(); entries[PREFIX+'unlisted'] = b'not in inventory'; check(entries, 11)
        entries = fixture(); entries['elsewhere/content_shell'] = elf(); check(entries, 11)
        entries = fixture(); entries['elsewhere/pen_browser'] = elf(); check(entries, 11)
        entries = fixture(); entries[PREFIX+'pen_browser'] = elf(62); seal(entries); check(entries, 11)
        entries = fixture(); entries[PREFIX+'gpu/modules/5.10.160/bifrost_kbase.ko'] = elf(elf_type=1); seal(entries); check(entries)
        for name, payload in (
            ('gpu/modules/5.10.160/bifrost_kbase.ko', elf(62, 1)),
            ('gpu/modules/5.10.160/bifrost_kbase.ko', elf()),
            ('gpu/modules/bifrost_kbase.ko', elf(elf_type=1)),
            ('gpu/modules/5.10.160/nested/bifrost_kbase.ko', elf(elf_type=1)),
            ('lib/relocatable.so', elf(elf_type=1)),
            ('gpu/modules/5.10.160/bifrost_kbase.ko', b'not ELF')):
            entries = fixture(); entries[PREFIX+name] = payload; seal(entries); check(entries, 11)
        entries = fixture(); entries[JSAPI] = elf(62); seal(entries); check(entries, 12)
        entries = fixture(); entries[PREFIX+'pen_browser'] = b'not ELF'; seal(entries); check(entries, 11)
        entries = fixture(); change(entries, CONTRACT, lambda v: v.update(jsapi_sha256='f'*64)); check(entries, 12)
        entries = fixture(); change(entries, RUNTIME, lambda v: v['files'][0].update(sha256='f'*64)); check(entries, 12)
        entries = fixture(); change(entries, RUNTIME, lambda v: v['files'].append(copy.deepcopy(v['files'][0]))); check(entries, 11)
        entries = fixture(); change(entries, RUNTIME, lambda v: v.update(launcher='diagnostic_shell')); check(entries, 11)
        entries = fixture(); change(entries, RUNTIME, lambda v: v.update(unstripped_content_sha256='d'*64)); check(entries, 12)
        entries = fixture(); change(entries, BUILD, lambda v: v.update(sha256='d'*64)); check(entries, 12)
        entries = fixture(); change(entries, BUILD, lambda v: v['source_inputs'].update({'jsapi/source.cc': 'f'*64})); check(entries, 12)
        entries = fixture(); change(entries, APP, lambda v: v.update(version='1.2.4')); check(entries, 9)
        entries = fixture(); change(entries, APP, lambda v: v.update(schema_version=True)); check(entries, 9)
        entries = fixture(); change(entries, CONTRACT, lambda v: v.update(version='chromium-standalone-v2')); check(entries, 12)
        # Public, synthetic test text, never a real bearer credential.
        upload = dict(endpoint='https://cdn.ls-jl.cn/api/logs', token='public-fixture-only-NOT-a-credential-0123456789')
        entries = fixture(); entries[UPLOAD] = raw(upload); seal(entries)
        check(entries, attrs={UPLOAD: stat.S_IFREG | 0o600})
        # Invited beta policy can be packaged for manual install, never OTA.
        entries = fixture(); entries[UPLOAD] = raw(dict(upload, startup_policy='beta-auto-v1')); seal(entries)
        check(entries, 8, attrs={UPLOAD: stat.S_IFREG | 0o600})
        entries = fixture(); entries[UPLOAD] = raw(upload); seal(entries)
        check(entries, 8)  # Default 0755 is invalid for an upload sidecar.
        change(entries, CONTRACT, lambda v: v['package_assets'].pop(UPLOAD))
        check(entries, 12, attrs={UPLOAD: stat.S_IFREG | 0o600})
        entries = fixture(); entries[UPLOAD] = raw(dict(upload, endpoint='https://evil.invalid')); seal(entries)
        check(entries, 8, attrs={UPLOAD: stat.S_IFREG | 0o600})
        check(fixture(), 7, compression=zipfile.ZIP_STORED,
              patch=lambda data: data.replace(b'CRC fixture payload', b'CRC fixture payloae'))
        check(fixture(), 3, patch=lambda data: data[:-1])
        # A compressed multi-MiB payload exercises bounded streaming, not read-all.
        entries = fixture(); entries[PREFIX+'large.dat'] = b'x'*(12*1024*1024); seal(entries); check(entries)
        print(f'Actual archive verifier policy: {count} real ZIP/identity/startup/CRC/hash/binding/cancel fixtures passed')


if __name__ == '__main__':
    run()
