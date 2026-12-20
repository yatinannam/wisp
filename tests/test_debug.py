import numpy as np

from wisp.debug import draw
from wisp.tracker import Hand, TrackResult


def result_at(x, y):
    points = np.zeros((21, 3), np.float32)
    points[:, 0], points[:, 1] = x, y
    return TrackResult(1, 0.0, 0.02, (Hand(points, "Right", 0.9),), 16 / 9)


def test_draw_leaves_the_camera_frame_alone():
    image = np.full((360, 640, 3), 50, np.uint8)
    before = image.copy()
    shown = draw(image, result_at(0.25, 0.5), ["Camera 30 FPS"])
    assert np.array_equal(image, before)
    assert not np.array_equal(shown, before)
    assert shown.shape == image.shape


def test_hand_is_drawn_on_the_mirrored_side():
    shown = draw(np.zeros((360, 640, 3), np.uint8), result_at(0.25, 0.5), [])
    assert shown[180, 480].any()
    assert not shown[180, 160].any()


def test_picture_is_mirrored():
    image = np.zeros((10, 20, 3), np.uint8)
    image[:, 0] = 255
    assert draw(image, None, [])[5, 19].all()


def test_landmarks_outside_the_frame_do_not_crash():
    draw(np.zeros((360, 640, 3), np.uint8), result_at(-3.0, 9.0), [])


def test_a_large_picture_is_shown_smaller_in_the_same_shape():
    assert draw(np.zeros((720, 1280, 3), np.uint8), result_at(0.5, 0.5), ["text"]).shape == (450, 800, 3)
