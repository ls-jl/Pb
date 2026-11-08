"""Native Profile test coordinates matching the production Views list geometry."""
from dataclasses import dataclass

from miniapp_rotation_trial import raw_point
from native_rotated_chrome_checks import panel_bounds


@dataclass(frozen=True)
class ProfileGeometry:
    width: int = 960
    height: int = 266
    rotation: int = 270
    crop: tuple = (113, 378, 0, 960)

    @property
    def toolbar(self):
        return 80 if self.width < self.height else 44

    def raw(self, x, y):
        assert 0 <= x < self.width and 0 <= y < self.height, 'Outside the verified panel'
        return raw_point(x, y, self.width, self.height, self.rotation, self.crop)

    def button(self, index):
        assert 0 <= index < 5
        if self.width < self.height:
            start, end = self.width * index // 5, self.width * (index + 1) // 5
            return (start + end) / 2, 59
        size = min(80, max(1, self.width // 12))
        return self.width - (5 - index - .5) * size, 22

    def menu(self, index):
        assert 0 <= index < 6
        columns, rows = (2, 3) if self.width < self.height else (3, 2)
        left, top, width, height = panel_bounds(self.width, self.height, self.toolbar)
        left += 1; top += 1; width -= 2; height -= 2
        cell_height = (height - 20) // rows
        return (left + (index % columns + .5) * width / columns,
                top + (index // columns + .5) * cell_height)

    def max_scroll(self, count):
        assert count > 0
        return max(0, count * 56 + 8 - (self.height - self.toolbar - 32))

    def row(self, index, count=None, bottom=False):
        assert index >= 0 and (count is None or index < count)
        assert not bottom or count is not None
        y = self.toolbar + 32 + 8 + 24 + index * 56
        if bottom:
            y -= self.max_scroll(count)
        assert self.toolbar + 32 <= y < self.height, 'Scroll the list before targeting this row'
        return self.width / 2, y

    def bottom_drag(self, count):
        if not self.max_scroll(count):
            return None
        x = self.width * 5 / 6
        return (*self.raw(x, self.height - 46), *self.raw(x, self.toolbar + 36))

    def fixture_write(self):
        return 200, self.toolbar + 106
