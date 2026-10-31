"""AUD parsing for the finite independent H264 sender, not a production parser."""
import unittest
from generate_gpu_rtc_packets import access_units


class AccessUnitTests(unittest.TestCase):
    def test_mixed_start_codes_headers_and_multiple_slices(self):
        headers=b'\0\0\0\1\x67sps\0\0\1\x68pps'
        first=b'\0\0\1\x09aud\0\0\0\1\x65idr\0\0\1\x65slice'
        second=b'\0\0\0\1\x09aud\0\0\1\x41delta'
        self.assertEqual(access_units(headers+first+second),[(headers+first,True),(second,False)])

    def test_missing_boundaries_or_coded_picture_fail(self):
        for payload in (b'',b'prefix\0\0\1\x09aud',b'\0\0\1',b'\0\0\1\x65idr',
                b'\0\0\1\x09aud',b'\0\0\1\x09aud\0\0\1\x09aud\0\0\1\x65idr',
                b'\0\0\1\x09aud\0\0\1\x00invalid'):
            with self.subTest(payload=payload),self.assertRaises(AssertionError):access_units(payload)


if __name__=='__main__':unittest.main()
