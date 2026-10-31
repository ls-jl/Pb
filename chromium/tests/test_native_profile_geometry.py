import unittest

from native_profile_geometry import ProfileGeometry
from native_rotated_chrome_checks import chrome_points


class ProfileGeometryTests(unittest.TestCase):
    def test_original_landscape_targets_and_fixed_bottom_are_preserved(self):
        geometry = ProfileGeometry()
        self.assertEqual(geometry.button(4), (920, 22))
        self.assertEqual(geometry.fixture_write(), (200, 150))
        self.assertEqual(geometry.row(2), (480, 220))
        self.assertEqual(geometry.max_scroll(5), 98)
        self.assertEqual(geometry.max_scroll(6), 154)
        self.assertEqual(geometry.row(4, 5, bottom=True), (480, 234))
        self.assertEqual(geometry.row(5, 6, bottom=True), (480, 234))
        self.assertIsNotNone(geometry.bottom_drag(5))
        with self.assertRaises(AssertionError): geometry.row(4)

    def test_y07_uses_portrait_menu_and_complete_visible_lists(self):
        geometry = ProfileGeometry(568, 1210, 180, (0, 568, 0, 1210))
        points = chrome_points(568, 1210, 80)
        for index in range(5):
            self.assertEqual(geometry.button(index)[0], (56.5, 170, 283.5, 397, 511)[index])
            self.assertEqual(geometry.button(index)[1], points['buttons'][index][1])
        for index in range(6): self.assertEqual(geometry.menu(index), points['menu'][index])
        for index in range(6): self.assertEqual(geometry.row(index), points['rows'][index])
        self.assertEqual(geometry.fixture_write(), (200, 186))
        self.assertEqual(geometry.row(5, 6, bottom=True), (284, 424))
        self.assertEqual(geometry.max_scroll(6), 0)
        self.assertIsNone(geometry.bottom_drag(6))
        with self.assertRaises(AssertionError): geometry.raw(568, 0)


if __name__ == '__main__': unittest.main()
