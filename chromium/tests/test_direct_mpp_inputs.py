"""Payload/source integrity fixtures, not ELF or hardware acceptance."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from direct_mpp_inputs import verify_candidate


class CandidateTests(unittest.TestCase):
    def test_exact_inputs_payload_and_no_link_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);project=root/'project';candidate=root/'build/candidate'
            project.mkdir();candidate.mkdir(parents=True)
            (project/'sources.json').write_text(json.dumps({'mpp':{'revision':'a'*40}}))
            manifest={'kind':'direct-mpp-native-candidate','inputs':{'mpp_revision':'a'*40,'sources':{}},'files':{},'compile_commands_sha256':{}}
            sources=['media/'+name for name in ('CMakeLists.txt','exports.map','pen_mpp.cc','pen_mpp.h','pen_mpp_allocator.c')]
            sources+=['media-toolchain.cmake','media_source.py','tests/direct_mpp_probe.cc','build_direct_mpp.py']
            files=['direct-mpp-probe','lib/libpen_mpp.so','lib/libpen_mpp.so.1','lib/libpen_mpp.so.1.0.0',
                'lib/librockchip_mpp.so.1','licenses/mpp/Apache-2.0','licenses/mpp/MIT','licenses/project-LICENSE']
            for paths,base,key in ((sources,project,manifest['inputs']['sources']),(files,candidate,manifest['files'])):
                for name in paths:
                    path=base/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(name)
                    key[name]=hashlib.sha256(path.read_bytes()).hexdigest()
            for name in ('mpp','adapter'):
                path=candidate.parent/name/'compile_commands.json';path.parent.mkdir();path.write_text('[]')
                manifest['compile_commands_sha256'][name]=hashlib.sha256(path.read_bytes()).hexdigest()
            marker=candidate/'adapter-manifest.json';marker.write_text(json.dumps(manifest))
            self.assertEqual(verify_candidate(candidate,project),manifest)
            extra=candidate/'lib/libv4l-rkmpp.so';extra.touch()
            with self.assertRaisesRegex(AssertionError,'Unlisted'):verify_candidate(candidate,project)
            extra.unlink()
            core=candidate/'lib/libpen_mpp.so.1';core.unlink()
            outside=root/'outside';outside.write_text('lib/libpen_mpp.so.1');core.symlink_to(outside)
            with self.assertRaisesRegex(AssertionError,'Escaping'):verify_candidate(candidate,project)
            core.unlink();core.write_text('lib/libpen_mpp.so.1')
            (project/'media/pen_mpp.h').write_text('changed ABI')
            with self.assertRaisesRegex(AssertionError,'Stale'):verify_candidate(candidate,project)


if __name__=='__main__':unittest.main()
