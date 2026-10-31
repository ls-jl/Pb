"""Host integration-image checks; use the pinned chromium/requirements.txt venv."""
import unittest
from PIL import Image
from native_overflow_checks import logical_menu
from miniapp_rotation_trial import scanout_point


class OverflowImageTests(unittest.TestCase):
    def test_real_pillow_readback_uses_the_same_four_direction_mapping(self):
        for angle in (0,90,180,270):
            width,height=66,120
            logical=Image.new('RGB',(width,height))
            for x,y,rgb in ((40,60,(10,20,30)),(48,90,(220,230,240))):logical.putpixel((x,y),rgb)
            scanout=Image.new('RGB',(height,width) if angle in (90,270) else (width,height))
            for y in range(height):
                for x in range(width):scanout.putpixel(scanout_point(x,y,width,height,angle),logical.getpixel((x,y)))
            self.assertEqual(logical_menu(scanout,width,height,44,angle).tobytes(),
                logical.crop((width-width*2//3+12,56,width-12,height-2)).tobytes())


if __name__=='__main__':unittest.main()
