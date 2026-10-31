"""Run the real host generator and enforce its browser fixture identity."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from native_hevc_checks import verify_fixture


class HevcFixtureTests(unittest.TestCase):
    def test_generated_main8_source_and_payload_cannot_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'fixture'
            subprocess.run([sys.executable,str(Path(__file__).with_name('generate_hevc_browser_fixture.py')),
                '--output',str(root)],check=True,timeout=30,stdout=subprocess.DEVNULL)
            record=verify_fixture(root)
            self.assertEqual(record['frames'],60)
            packets=json.loads((root/'hevc-packets.json').read_text())
            self.assertEqual(len(packets['frames']),12)
            self.assertEqual([row['timestamp'] for row in packets['frames']],list(range(0,1200000,100000)))
            for frame in packets['frames']:
                self.assertEqual([(p['x'],p['y']) for p in frame['colors']],[(72,72),(136,72),(200,72)])
                self.assertEqual(len({tuple(p['rgb']) for p in frame['colors']}),3)
                self.assertTrue(all(p['yuv'][1]!=p['yuv'][2] for p in frame['colors']))
            payload=root/'hevc-main8.mp4';original=payload.read_bytes();payload.write_bytes(original+b'changed')
            with self.assertRaises(AssertionError):verify_fixture(root)
            payload.write_bytes(original)
            metadata=root/'fixture-manifest.json'
            record['metadata']['streams'][0]['profile']='Main 10';metadata.write_text(json.dumps(record))
            with self.assertRaises(AssertionError):verify_fixture(root)


if __name__=='__main__':unittest.main()
