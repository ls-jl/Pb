"""Host integration-image checks; use the pinned chromium/requirements.txt venv."""
import unittest
from PIL import Image
from native_overflow_checks import logical_menu
from miniapp_rotation_trial import scanout_point


class OverflowImageTests(unittest.TestCase):
    def test_real_pillow_readback_uses_the_same_four_direction_mapping(self):
        cases=((180,120,44,(72,56,168,118)),(120,180,80,(12,92,108,142)),
               (180,120,0,(72,12,168,118)),(120,180,0,(12,12,108,142)))
        for width,height,toolbar,bounds in cases:
            for angle in (0,90,180,270):
                with self.subTest(width=width,height=height,toolbar=toolbar,angle=angle):
                    logical=Image.new('RGB',(width,height))
                    logical.putdata([(x%256,y%256,(x*y)%256) for y in range(height) for x in range(width)])
                    scanout=Image.new('RGB',(height,width) if angle in (90,270) else (width,height))
                    for y in range(height):
                        for x in range(width):scanout.putpixel(scanout_point(x,y,width,height,angle),logical.getpixel((x,y)))
                    self.assertEqual(logical_menu(scanout,width,height,toolbar,angle).tobytes(),logical.crop(bounds).tobytes())

    def test_invalid_portrait_toolbar_remains_rejected(self):
        with self.assertRaises(AssertionError):logical_menu(Image.new('RGB',(66,120)),66,120,44,0)


if __name__=='__main__':unittest.main()
