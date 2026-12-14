# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real Git/gitlink replay and refusal checks, without network or shared indexes."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from source_patches import dependency_scope, git, verify_repository


def run(source, *args):
    return git(source, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
               *args, stderr=subprocess.PIPE)


def commit(source):
    run(source, 'add', '.');run(source, 'commit', '-qm', 'fixture')
    return git(source, 'rev-parse', 'HEAD', text=True).strip()


class SourcePatchTests(unittest.TestCase):
    def fixture(self, root):
        self.project=root/'project';self.project.mkdir()
        origin=root/'dependency';origin.mkdir();run(origin,'init','-q')
        (origin/'packet.cc').write_text('original\n');(origin/'other.cc').write_text('untouched\n')
        self.revision=commit(origin)
        self.source=root/'source';self.source.mkdir();run(self.source,'init','-q')
        run(self.source,'-c','protocol.file.allow=always','submodule','add','-q',str(origin),'third_party/webrtc')
        commit(self.source)
        self.repo=self.source/'third_party/webrtc'
        self.series=self.project/'dependency-patches/webrtc/series';self.series.parent.mkdir(parents=True)
        self.series.write_text('0001.patch\n')
        (self.repo/'packet.cc').write_text('detached\n')
        (self.series.parent/'0001.patch').write_bytes(git(self.repo,'diff'))
        self.spec=dict(patched_dependencies={'third_party/webrtc':dict(revision=self.revision,
            patch_series='dependency-patches/webrtc/series')})

    def test_actual_gitlink_and_private_replay_preserve_both_indexes(self):
        with tempfile.TemporaryDirectory() as directory:
            self.fixture(Path(directory))
            indexes=[Path(git(repo,'rev-parse','--path-format=absolute','--git-path','index',text=True).strip())
                     for repo in (self.source,self.repo)]
            before=[path.read_bytes() for path in indexes]
            repo,series=dependency_scope(self.project,self.source,'third_party/webrtc',self.spec)
            receipt=verify_repository(repo,series)
            self.assertEqual(receipt[0]['file'],'0001.patch');self.assertEqual(len(receipt[0]['sha256']),64)
            self.assertEqual([path.read_bytes() for path in indexes],before)
            (self.repo/'packet.cc').write_text('unexpected\n')
            with self.assertRaises(subprocess.CalledProcessError):verify_repository(repo,series)
            self.assertEqual([path.read_bytes() for path in indexes],before)

    def test_wrong_revision_gitlink_extra_edits_and_staging_are_refused(self):
        for fault in ('revision','gitlink','extra','staged'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as directory:
                self.fixture(Path(directory))
                if fault=='revision':self.spec['patched_dependencies']['third_party/webrtc']['revision']='0'*40
                elif fault=='gitlink':run(self.source,'rm','--cached','-q','third_party/webrtc')
                elif fault=='extra':(self.repo/'other.cc').write_text('unreviewed\n')
                else:run(self.repo,'add','packet.cc')
                with self.assertRaises((AssertionError,subprocess.CalledProcessError)):
                    repo,series=dependency_scope(self.project,self.source,'third_party/webrtc',self.spec)
                    verify_repository(repo,series)

    def test_new_files_are_verified_and_unsafe_or_duplicate_series_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            self.fixture(Path(directory))
            patch=self.series.parent/'0001.patch'
            with patch.open('ab') as stream:
                stream.write(b'diff --git a/new.cc b/new.cc\nnew file mode 100644\n--- /dev/null\n+++ b/new.cc\n@@ -0,0 +1 @@\n+new\n')
            (self.repo/'new.cc').write_text('new\n')
            verify_repository(self.repo,self.series)
            (self.repo/'new.cc').write_text('wrong\n')
            with self.assertRaises(subprocess.CalledProcessError):verify_repository(self.repo,self.series)
            for value in ('0001.patch\n0001.patch\n','../0001.patch\n','/tmp/0001.patch\n',''):
                self.series.write_text(value)
                with self.assertRaises(AssertionError):verify_repository(self.repo,self.series)


if __name__=='__main__':unittest.main()
