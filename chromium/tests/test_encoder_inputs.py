"""Exercise the production encoder provenance gate without a device or SDK."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from encoder_inputs import verify_encoder,digest


class EncoderInputsTests(unittest.TestCase):
    def test_current_sources_payload_and_compile_recipe_are_all_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);project=root/'project';project.mkdir()
            candidate=root/'build/candidate';candidate.mkdir(parents=True)
            (project/'sources.json').write_text(json.dumps({'mpp':{'revision':'fixed'}}))
            sources=['encoder/'+name for name in ('CMakeLists.txt','exports.map','pen_mpp_encoder.cc',
                'pen_mpp_encoder.h','pen_mpp_encoder_limits.h','pen_mpp_encoder_annexb.h')]
            sources+=['build_mpp_encoder.py','encoder_inputs.py','media-toolchain.cmake','tests/mpp_encoder_probe.cc','media/pen_mpp.h']
            files=['lib/'+name for name in ('libpen_mpp_encoder.so','libpen_mpp_encoder.so.1',
                'libpen_mpp_encoder.so.1.0.0','libpen_mpp.so.1','librockchip_mpp.so.1')]
            files+=['mpp-encoder-probe','licenses/mpp/Apache-2.0','licenses/mpp/MIT','licenses/project-LICENSE']
            for base,names in ((project,sources),(candidate,files)):
                for name in names:
                    path=base/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('sealed:'+name)
            commands=candidate.parent/'objects/compile_commands.json';commands.parent.mkdir();commands.write_text('[]')
            manifest={'inputs':{'kind':'native-production-mpp-encoder','mpp_revision':'fixed',
                'source':{name:digest(project/name) for name in sources}},
                'files':{name:digest(candidate/name) for name in files},'compile_commands_sha256':digest(commands)}
            metadata=candidate/'encoder-manifest.json';metadata.write_text(json.dumps(manifest))
            self.assertEqual(verify_encoder(candidate,project),manifest)
            for path in (project/'encoder/pen_mpp_encoder.cc',candidate/'lib/libpen_mpp_encoder.so.1',commands):
                original=path.read_bytes();path.write_bytes(original+b'changed')
                with self.assertRaises(AssertionError):verify_encoder(candidate,project)
                path.write_bytes(original)
            extra=candidate/'unlisted.so';extra.touch()
            with self.assertRaisesRegex(AssertionError,'Unlisted'):verify_encoder(candidate,project)
            extra.unlink()
            manifest['inputs']['source'].pop(sources[0]);metadata.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(AssertionError,'source identity'):verify_encoder(candidate,project)


if __name__=='__main__':unittest.main()
