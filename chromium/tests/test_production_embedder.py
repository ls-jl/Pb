import json
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stage_embedder import inputs, stage
from verify_embedder_deps import check
from collect_gpu_scope import classify, validate

ROOT = Path(__file__).resolve().parents[1]


class EmbedderTests(unittest.TestCase):
    def test_profile_shader_directories_use_the_loaded_store_and_preserve_guest_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);binary=root/'shader-cache-test'
            libraries=subprocess.check_output(['pkg-config','--cflags','--libs','sqlite3','glib-2.0'],text=True).split()
            subprocess.run(['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-pthread','-I'+str(ROOT/'embedder'),
                str(ROOT/'tests/browser_shader_cache_test.cc'),str(ROOT/'embedder/pen_browser_store.cc'),
                *libraries,'-o',str(binary)],check=True,timeout=40)
            subprocess.run([str(binary),str(root/'owned')],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_tab_departure_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable=Path(temporary)/'tab-departure-test'
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O1','-fsanitize=address,undefined',
                '-fno-pie','-no-pie','-I'+str(ROOT/'embedder'),
                str(ROOT/'tests/tab_departure_test.cc'),str(ROOT/'embedder/pen_tab_departure.cc'),
                '-o',str(executable)],check=True,timeout=30)
            subprocess.run([str(executable)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_native_dialog_fixture_requires_trusted_controls(self):
        program = r'''
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[1], 'utf8');
const controls = {go:{getBoundingClientRect:()=>({toJSON:()=>({})})}, next:{getBoundingClientRect:()=>({toJSON:()=>({})})}, header:{}};
const calls = [];
const context = {
  document:{querySelector:()=>controls.header, getElementById:id=>controls[id]},
  innerWidth:960, innerHeight:222, window:{},
  alert:message=>calls.push(['alert',message]),
  confirm:message=>(calls.push(['confirm',message]),true),
  prompt:(message,initial)=>(calls.push(['prompt',initial]),'abcq')
};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0], context);
const probe = ()=>JSON.parse(JSON.stringify(context.window.dialogProbe()));
controls.go.onclick({isTrusted:false});controls.next.onclick({isTrusted:false});
assert.deepEqual(calls,[]);assert.equal(probe().kind,'alert');
const kinds=['alert','yes','no','prompt','prompt-cancel','reentrant','navigation','home'];
for (const [index,kind] of kinds.entries()) {
  assert.equal(probe().kind,kind);controls.go.onclick({isTrusted:true});
  assert.equal(probe().results.length,index+1);
  assert.equal(probe().results[index].kind,kind);
  controls.next.onclick({isTrusted:true});
}
assert.equal(calls.length,9);assert.equal(probe().kind,'home');
assert.equal(probe().results[3].value,'abcq');
const listeners=[];const navigations=[];
const leave={...context,window:{},location:{search:'?leave=1',assign:url=>navigations.push(url)},
  URLSearchParams,addEventListener:(name,handler)=>listeners.push([name,handler])};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0], leave);
controls.go.onclick({isTrusted:false});assert.equal(leave.window.dialogProbe().armed,false);
controls.go.onclick({isTrusted:true});controls.go.onclick({isTrusted:true});
assert.equal(leave.window.dialogProbe().armed,true);assert.equal(listeners.length,1);
let prevented=false;
const event={preventDefault:()=>prevented=true};listeners[0][1](event);
assert.equal(prevented,true);assert.equal(event.returnValue,'');
controls.next.onclick({isTrusted:false});assert.equal(navigations.length,0);
controls.next.onclick({isTrusted:true});assert.deepEqual(navigations,['/dialog-seat.html?arrived=1']);
const popups=[];
const popup={...leave,window:{open:(...args)=>popups.push(args)},
  location:{search:'?leave=1&popup=1',assign:()=>{throw Error('Popup must not navigate its opener');}}};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0], popup);
controls.next.onclick({isTrusted:false});assert.equal(popups.length,0);
controls.next.onclick({isTrusted:true});
assert.deepEqual(popups,[['/dialog-seat.html?arrived=1','_blank']]);
'''
        subprocess.run(['node','-e',program,str(ROOT/'tests/fixtures/dialog-seat.html')],
            check=True,timeout=10)

    def test_production_dialog_completion_and_geometry_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable=Path(temporary)/'dialog-state-test'
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O1','-fsanitize=address,undefined',
                '-fno-pie','-no-pie','-I'+str(ROOT/'embedder'),str(ROOT/'tests/web_dialog_state_test.cc'),
                '-o',str(executable)],check=True,timeout=30)
            subprocess.run([str(executable)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_profile_transition_fixture_only_locks_fresh_owned_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary);binary=directory/'profile-transition-fixture';database=directory/'profile'
            libraries=subprocess.check_output(['pkg-config','--cflags','--libs','sqlite3','glib-2.0'],text=True).split()
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O1','-fsanitize=address,undefined',
                '-fno-pie','-no-pie','-I'+str(ROOT/'embedder'),str(ROOT/'tests/profile_transition_fixture.cc'),
                str(ROOT/'embedder/pen_browser_store.cc'),*libraries,'-o',str(binary)],check=True,timeout=30)
            env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            url='http://127.0.0.1:49153/data-seat.html?marker=base'
            subprocess.run([str(binary),'seed',str(database),url],check=True,env=env,timeout=10)
            path=database/'browser.sqlite3'
            with sqlite3.connect(path) as connection:
                self.assertEqual(connection.execute('SELECT id,name FROM profiles ORDER BY id').fetchall(),[(1,'DEFAULT'),(2,'LEFT'),(3,'RIGHT')])
                self.assertEqual(connection.execute("SELECT value FROM meta WHERE key='active_profile_id'").fetchone(),('1',))
            before=path.read_bytes();ready=directory/'ready';stop=directory/'stop'
            process=subprocess.Popen([str(binary),'lock',str(path),str(ready),str(stop)],env=env,
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                deadline=time.monotonic()+3
                while not ready.exists() and time.monotonic()<deadline and process.poll() is None:time.sleep(.01)
                self.assertEqual(json.loads(ready.read_text())['pid'],process.pid)
                with sqlite3.connect(path,timeout=0) as connection:
                    with self.assertRaisesRegex(sqlite3.OperationalError,'locked'):
                        connection.execute("UPDATE meta SET value='3' WHERE key='active_profile_id'")
                stop.touch();stdout,stderr=process.communicate(timeout=3)
                self.assertEqual(process.returncode,0,(stdout,stderr))
                self.assertEqual(path.read_bytes(),before,'The lock fixture changed the database')
                result=subprocess.run([str(binary),'seed',str(database),url],env=env,capture_output=True,timeout=10)
                self.assertEqual(result.returncode,3);self.assertEqual(path.read_bytes(),before)
            finally:
                if process.poll() is None:
                    stop.touch()
                    try:process.communicate(timeout=3)
                    except subprocess.TimeoutExpired:process.kill();process.communicate(timeout=3)

    def test_production_keyboard_edit_ranges_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable = Path(temporary) / 'keyboard-edit-test'
            subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O1',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I'+str(ROOT/'embedder'),
                str(ROOT/'tests/keyboard_edit_test.cc'), '-o', str(executable)], check=True, timeout=30)
            subprocess.run([str(executable)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                         UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_control_decoder_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable=Path(temporary)/'control-test'
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O1',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'embedder'),
                str(ROOT/'tests/control_test.cc'),str(ROOT/'embedder/pen_control.cc'),'-o',str(executable)],check=True,timeout=30)
            subprocess.run([str(executable)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    def test_production_preferences_navigation_and_exit_protocol(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable = Path(temporary) / 'preferences-test'
            libraries = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'glib-2.0'], text=True).split()
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(ROOT / 'embedder'), '-I' + str(ROOT / 'shared'),
                str(ROOT / 'tests/preferences_test.cc'), str(ROOT / 'embedder/pen_preferences.cc'),
                str(ROOT / 'embedder/pen_strings.cc'), str(ROOT / 'embedder/pen_exit.cc'),
                *libraries, '-o', str(executable)], check=True, timeout=30)
            subprocess.run([str(executable)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_views_geometry(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable = Path(temporary) / 'ui-geometry-test'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(ROOT / 'embedder'), str(ROOT / 'tests/ui_geometry_test.cc'),
                '-o', str(executable)], check=True, timeout=30)
            subprocess.run([str(executable)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                         UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_store_atomic_bootstrap(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            executable = directory / 'store-bootstrap-test'
            libraries = subprocess.check_output(
                ['pkg-config', '--cflags', '--libs', 'sqlite3', 'glib-2.0'], text=True).split()
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-pthread',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-O1', '-g',
                '-I' + str(ROOT / 'embedder'), str(ROOT / 'tests/browser_store_bootstrap_test.cc'),
                str(ROOT / 'embedder/pen_browser_store.cc'), '-Wl,--wrap=fsync', *libraries,
                '-o', str(executable)], check=True, timeout=40)
            env = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                       UBSAN_OPTIONS='halt_on_error=1')
            subprocess.run([str(executable), 'faults', str(directory / 'faults')],
                           check=True, env=env, timeout=10)
            interrupted = directory / 'interrupted'
            result = subprocess.run([str(executable), 'crash', str(interrupted)], env=env, timeout=10)
            self.assertEqual(result.returncode, 86)
            self.assertFalse((interrupted / 'browser.sqlite3').exists())
            stages = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                      for path in interrupted.glob('browser.sqlite3.initializing-*')}
            self.assertTrue(stages)
            subprocess.run([str(executable), 'retry', str(interrupted)], check=True, env=env, timeout=10)
            self.assertEqual(stages, {name: hashlib.sha256((interrupted / name).read_bytes()).hexdigest()
                                     for name in stages})

    def test_production_store_imports_live_wpe_wal_without_writing_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            fixture = directory / 'wpe-fixture'
            test = directory / 'browser-store-test'
            native = ['-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-O1', '-g']
            libraries = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'sqlite3', 'glib-2.0'], text=True).split()
            project = ROOT.parent
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', *native,
                '-I' + str(project / 'wpe-drm'), str(ROOT / 'tests/wpe_migration_fixture.c'),
                str(project / 'wpe-drm/browser-profile-store.c'), *libraries, '-o', str(fixture)], check=True, timeout=40)
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-pthread', *native,
                '-I' + str(ROOT / 'embedder'), str(ROOT / 'tests/browser_store_test.cc'),
                str(ROOT / 'embedder/pen_browser_store.cc'), *libraries, '-o', str(test)], check=True, timeout=40)
            probe = directory / 'migration-probe'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', *native,
                '-I' + str(ROOT / 'embedder'), str(ROOT / 'tests/browser_migration_probe.cc'),
                str(ROOT / 'embedder/pen_browser_store.cc'), *libraries, '-o', str(probe)], check=True, timeout=40)
            env = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1')
            source = directory / 'wpe.sqlite3'
            owner = subprocess.Popen([str(fixture), str(source), str(directory / 'wpe-profiles')],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
            try:
                while True:
                    line = owner.stdout.readline()
                    if line.strip() == 'READY': break
                    if not line: self.fail('WPE fixture failed: ' + owner.stderr.read())
                before = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                          (source, Path(str(source) + '-wal'))}
                subprocess.run([str(test), str(source), str(directory / 'chromium')], check=True, env=env, timeout=30)
                counts = json.loads(subprocess.check_output([str(probe), str(source), str(directory / 'probe-copy')],
                    env=env, text=True, timeout=10))
                self.assertEqual(counts['profiles'], 2)
                self.assertEqual(counts['tabs'], 4)
                self.assertEqual(counts['back'], 4)
                self.assertEqual(counts['forward'], 4)
                self.assertEqual(counts['history'], 1)
                self.assertEqual(counts['bookmarks'], 1)
                self.assertTrue(counts['metadata_equal'])
                with sqlite3.connect(directory / 'probe-copy/browser.sqlite3') as changed:
                    changed.execute("UPDATE profiles SET name='different copied name' WHERE id=1")
                mismatch = subprocess.run([str(probe), str(source), str(directory / 'probe-copy')],
                    env=env, text=True, capture_output=True, timeout=10)
                self.assertEqual(mismatch.returncode, 1)
                self.assertIn('Migration metadata differs', mismatch.stderr)
                self.assertEqual(before, {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                 (source, Path(str(source) + '-wal'))})
            finally:
                owner.stdin.write('\n')
                owner.stdin.flush()
                owner.communicate(timeout=10)
                self.assertEqual(owner.returncode, 0)

    def test_production_keyboard_mailbox_and_queue_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable = Path(temporary) / 'keyboard-mailbox-test'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(ROOT / 'embedder'), str(ROOT / 'tests/keyboard_mailbox_test.cc'),
                str(ROOT / 'embedder/pen_keyboard_mailbox.cc'),
                str(ROOT / 'embedder/pen_keyboard_queue.cc'), '-o', str(executable)],
                check=True, timeout=30)
            subprocess.run([str(executable)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                         UBSAN_OPTIONS='halt_on_error=1'))

    def test_real_cookie_key_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable = Path(temporary) / 'cookie-key-test'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(ROOT / 'embedder'), str(ROOT / 'tests/cookie_key_test.cc'),
                '-o', str(executable)], check=True, timeout=30)
            subprocess.run([str(executable)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=0',
                         UBSAN_OPTIONS='halt_on_error=1'))

    def test_scope_checks_actual_mapping_and_roles(self):
        rows = [{'role': role, 'mali_maps': ['libmali.so.1'] if role in ('gpu', 'weston') else []}
                for role in ('browser', 'renderer', 'gpu', 'weston', 'zygote', 'utility')]
        validate(rows, 'scoped')
        rows[1]['mali_maps'] = ['libmali.so.1']
        with self.assertRaisesRegex(ValueError, 'leaked'):
            validate(rows, 'scoped')
        validate(rows, 'global')
        self.assertEqual(classify('/bin/pen_browser --type=renderer', '/a/pen_browser'), 'renderer')
        self.assertEqual(classify('/bin/pen_browser --type=gpu-process', '/a/pen_browser'), 'gpu')
        with self.assertRaisesRegex(ValueError, 'complete'):
            validate(rows[:2], 'global')

    def test_overlay_exact_replay_and_foreign_edits(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receipt = stage(root)
            self.assertEqual(stage(root, verify=True), receipt)
            original_times={name:(root/name).stat().st_mtime_ns for name in receipt}
            self.assertEqual(stage(root), receipt)
            self.assertEqual({name:(root/name).stat().st_mtime_ns for name in receipt},original_times)
            file = root / 'pen_browser/pen_main.cc'
            file.write_text('preserve local work')
            with self.assertRaisesRegex(ValueError, 'Preserve modified'):
                stage(root)
            self.assertEqual(file.read_text(), 'preserve local work')

    def test_overlay_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as temporary, tempfile.TemporaryDirectory() as outside:
            root = Path(temporary)
            (root / 'pen_browser').symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                stage(root)
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_dependency_gate_and_input_coverage(self):
        check(['//content/public/browser:browser', '//ui/views:views'])
        for label in ('//content/shell:content_shell_lib', '//content/web_test:web_test_browser',
                      '//ui/views:test_support', '//content/test:content_test_mojo_bindings',
                      '//device/vr/public/mojom/test:test_mojom'):
            with self.assertRaises(ValueError):
                check([label])
        mapping = inputs()
        sources = {name for name in mapping if name.endswith(('.cc', '.h', '.gn'))}
        disk = {'pen_browser/'+path.relative_to(ROOT/'embedder').as_posix()
                for path in (ROOT/'embedder').rglob('*')
                if path.is_file() and path.suffix in ('.cc', '.h', '.gn')}
        disk.update(json.loads((ROOT/'media/overlay.json').read_text()).values())
        disk.update(json.loads((ROOT/'encoder/overlay.json').read_text()).values())
        disk.update(json.loads((ROOT/'shared/overlay.json').read_text()).values())
        self.assertEqual(sources, disk)

    def test_gpu_wrapper_only_launches_gpu(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'runtime').mkdir()
            shutil.copy2(ROOT / 'runtime/gpu-launcher.sh', root / 'runtime/gpu-launcher.sh')
            mali = root / 'gpu/mali/lib'
            mali.mkdir(parents=True)
            (mali / 'libmali.so.1').touch()
            binary = root / 'pen_browser'
            binary.write_text('#!/bin/sh\nprintf "%s\\n" "$LD_LIBRARY_PATH" "$LD_PRELOAD" "$@"\n'
                'printf "driver-search=%s,%s,%s,%s;vendors=<%s>;backend=<%s>\\n" '
                '"$GBM_DRIVERS_PATH" "$LIBGL_DRIVERS_PATH" "$GBM_BACKENDS_PATH" '
                '"$__EGL_VENDOR_LIBRARY_DIRS" "$__EGL_VENDOR_LIBRARY_FILENAMES" "${GBM_BACKEND-unset}"\n')
            binary.chmod(0o755)
            launch = ['sh', str(root / 'runtime/gpu-launcher.sh'), str(binary)]
            valid = subprocess.run([*launch, '--type=gpu-process', '--token=preserved'],
                                   text=True, capture_output=True,env=dict(os.environ,
                                       GBM_DRIVERS_PATH='/foreign-driver',LIBGL_DRIVERS_PATH='/foreign-driver',
                                       GBM_BACKENDS_PATH='/foreign-driver',GBM_BACKEND='foreign',
                                       __EGL_VENDOR_LIBRARY_DIRS='/foreign-driver',
                                       __EGL_VENDOR_LIBRARY_FILENAMES='/foreign-vendor.json'))
            self.assertEqual(valid.returncode, 0)
            self.assertIn(str(mali), valid.stdout)
            self.assertIn('--token=preserved', valid.stdout)
            self.assertIn('driver-search=/dev/null,/dev/null,/dev/null,/dev/null;vendors=<>;backend=<unset>',valid.stdout)
            for arguments in (['--type=renderer'], [], ['--type=gpu-process', '--type=renderer'],
                              ['--type=gpu-process', '--type=gpu-process']):
                result = subprocess.run([*launch, *arguments], capture_output=True)
                self.assertEqual(result.returncode, 2)
            result = subprocess.run(['sh', str(root / 'runtime/gpu-launcher.sh'), '/bin/true',
                                     '--type=gpu-process'], capture_output=True)
            self.assertEqual(result.returncode, 2)


if __name__ == '__main__':
    unittest.main()
