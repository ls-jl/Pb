import unittest
from native_library_checks import verify_return


class LibraryTests(unittest.TestCase):
    def test_async_rebuild_must_keep_actual_scrolled_parent(self):
        good='Pen panel return panel=12 requested=260 actual=260\nPen list panel=12 page=0 scroll=260 rows=9\n'
        self.assertEqual(verify_return(good,12)['after_async_rebuild'],260)
        for wrong in (good.replace('scroll=260','scroll=0'),good.replace('actual=260','actual=0'),
                      good.replace('requested=260','requested=0'),good.replace('panel=12','panel=13')):
            with self.assertRaises(AssertionError):verify_return(wrong,12)


if __name__=='__main__':unittest.main()
