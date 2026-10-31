import copy
import unittest
from native_latency_checks import summarize_input


class LatencyTests(unittest.TestCase):
    def sample(self):
        rows = []
        for contact in range(2):
            for index, kind in enumerate(['pointerdown']+['pointermove']*12+['pointerup']):
                at = 100+contact*100+index*2
                rows.append(dict(type=kind, id=contact, timestamp=at, received=at+4,
                                 raf=at+12, x=200, y=100, width=960, height=222, coalesced=[at-1]))
        return dict(version=1, rows=rows, overflow=0, active=0)

    def test_separate_dispatch_from_raf_and_require_balanced_contacts(self):
        result = summarize_input(self.sample(), 2)
        self.assertEqual(result['dispatch_by_type']['pointerdown']['p95_ms'], 4)
        self.assertEqual(result['dispatch_to_raf']['p95_ms'], 8)
        self.assertEqual(result['coalesced_to_dispatch']['p95_ms'], 5)
        self.assertEqual(result['counts']['pointermove'], 24)
        summarize_input(self.sample(), 2, [(200,100)]*4)
        with self.assertRaises(AssertionError): summarize_input(self.sample(), 2, [(220,100)]*4)

    def test_missing_raf_clock_errors_overflow_and_unbalanced_stream_fail(self):
        for field, value in (('raf', None), ('received', 0), ('timestamp', float('nan')),
                             ('raf', 99), ('received', 9999), ('type', 'pointerup'), ('height',266)):
            sample = self.sample(); sample['rows'][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(AssertionError):
                summarize_input(sample, 2)
        for field, value in (('active', 1), ('overflow', 1)):
            sample = self.sample(); sample[field] = value
            with self.assertRaises(AssertionError): summarize_input(sample, 2)
        sample = copy.deepcopy(self.sample()); sample['rows'].pop()
        with self.assertRaises(AssertionError): summarize_input(sample, 2)
        sample = self.sample(); sample['rows'][0]['coalesced'] = [float('inf')]
        with self.assertRaises(AssertionError): summarize_input(sample, 2)


if __name__ == '__main__': unittest.main()
