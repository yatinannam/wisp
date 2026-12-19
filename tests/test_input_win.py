import numpy as np
import pytest

from wisp.input_win import to_absolute


@pytest.mark.parametrize(("start", "size"), [(0, 1920), (0, 1080), (-1920, 4480), (0, 7680), (-300, 1237)])
def test_every_pixel_survives_conversion(start, size):
    pixels = np.arange(start, start + size)
    units = np.array([to_absolute(int(p), start, size) for p in pixels])
    assert units.min() >= 0 and units.max() <= 65535
    # How Windows turns the units back into pixels.
    assert np.array_equal(start + (units * size >> 16), pixels)
