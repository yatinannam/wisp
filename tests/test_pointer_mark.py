"""The dot by the pointer: where it goes next to real Windows pointers, and how it and its messages are drawn.

Nothing here opens a window or moves the pointer. The overlay is made but never started.
"""

import ctypes
import statistics
import time
from ctypes import wintypes

import cv2
import numpy as np
import pytest

from wisp.gestures import Look, State
from wisp.overlay import GAP, SIDES, STAY, WORDS_GAP, Overlay, pointer_shape, user32
from wisp.pictures import AFTER_DOT, PAD, TEXT_WIDTH, TEAL, pointer_mark, pointer_mark_at, square

STATES = (State.HOVER, State.PRESSED, State.MOVE, State.SCROLL, State.DRAG, State.PAUSED, *Look)
POINTERS = {"arrow": 32512, "text": 32513, "hand": 32649, "busy": 32650, "move": 32646}
LONG = "Windows blocks Wisp here (administrator window)"
SIXTY = "A sixty character sentence that keeps going a little longer"
SCREEN = (0, 0, 1366, 768)


@pytest.fixture(scope="module")
def pointers():
    """Each pointer as Windows draws it now, and twice as large, as with a larger pointer size in Settings."""
    found = {}
    for name, number in POINTERS.items():
        handle = user32.LoadCursorW(None, ctypes.c_void_p(number))
        for ratio in (1.0, 2.0):
            found[name, ratio] = ((handle, ratio), *pointer_shape(handle, ratio))
    return found


def place(state, notice, scale, pointer, point, screen=SCREEN, side=SIDES[0]):
    made = Overlay(lambda: None)
    made._for, made._side = (state, notice, scale), side
    side, corner = made._where(pointer, wintypes.POINT(*point), screen)
    return made._picture(side), corner, side


def apart(picture, corner, pointer, point):
    """How many pixels of the picture lie on the pointer, and the shortest distance between the two."""
    _, shape, hot = pointer
    start = (point[0] - hot[0], point[1] - hot[1])
    left, top = min(corner[0], start[0]), min(corner[1], start[1])
    right = max(corner[0] + picture.shape[1], start[0] + shape.shape[1])
    bottom = max(corner[1] + picture.shape[0], start[1] + shape.shape[0])
    mark, seen = np.zeros((bottom - top, right - left), bool), np.zeros((bottom - top, right - left), bool)
    mark[corner[1] - top :, corner[0] - left :][: picture.shape[0], : picture.shape[1]] = picture[:, :, 3] > 40
    seen[start[1] - top :, start[0] - left :][: shape.shape[0], : shape.shape[1]] = shape
    distance = cv2.distanceTransform((~seen).astype(np.uint8), cv2.DIST_L2, 5)
    return int((mark & seen).sum()), float(distance[mark].min())


def solid_box(picture, corner):
    rows, columns = np.nonzero(picture[:, :, 3])
    return corner[0] + columns.min(), corner[1] + rows.min(), corner[0] + columns.max() + 1, corner[1] + rows.max() + 1


def test_every_pointer_is_measured(pointers):
    for (name, ratio), (_, shape, hot) in pointers.items():
        assert shape.any(), name
        assert 0 <= hot[0] < shape.shape[1] and 0 <= hot[1] < shape.shape[0], name
    assert pointers["arrow", 2.0][1].shape[0] == 2 * pointers["arrow", 1.0][1].shape[0]


@pytest.mark.parametrize("scale", [1.0, 1.25, 2.0])
def test_the_dot_is_never_under_the_pointer_but_stays_close(pointers, scale):
    for key, pointer in pointers.items():
        for state in STATES:
            picture, corner, side = place(state, None, scale, pointer, (600, 300))
            covered, gap = apart(picture, corner, pointer, (600, 300))
            assert side == SIDES[0], key
            assert covered == 0, (key, state)
            assert GAP * scale - 1.5 <= gap <= 7 * scale + 3, (key, state, gap)


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_messages_are_never_under_the_pointer(pointers, scale):
    for key, pointer in pointers.items():
        for state, notice in ((State.MOVE, "Move to drag"), (None, LONG), (State.PAUSED, SIXTY)):
            picture, corner, _ = place(state, notice, scale, pointer, (600, 300))
            covered, gap = apart(picture, corner, pointer, (600, 300))
            assert covered == 0 and gap >= WORDS_GAP * scale - 1.5, (key, notice)


def test_the_dot_does_not_move_when_the_hand_does_something_else(pointers):
    for key, pointer in pointers.items():
        corners = {place(state, None, 1.25, pointer, (600, 300))[1] for state in STATES}
        assert len(corners) == 1, key


@pytest.mark.parametrize(
    "point", [(1362, 400), (1300, 400), (680, 766), (680, 740), (1364, 766), (1300, 740), (2, 2), (1364, 2), (2, 766)]
)
@pytest.mark.parametrize("notice", [None, "Wisp is on", LONG, SIXTY])
def test_it_stays_on_the_screen_and_off_the_pointer(pointers, point, notice):
    for ratio in (1.0, 2.0):
        pointer = pointers["arrow", ratio]
        picture, corner, _ = place(State.HOVER, notice, 1.25, pointer, point)
        left, top, right, bottom = solid_box(picture, corner)
        assert left >= 0 and top >= 0 and right <= SCREEN[2] and bottom <= SCREEN[3]
        assert apart(picture, corner, pointer, point)[0] == 0


def test_the_dot_does_not_flip_back_and_forth_at_an_edge(pointers):
    pointer, y = pointers["arrow", 1.0], 300
    sides = {x: place(State.MOVE, "Move to drag", 1.0, pointer, (x, y))[2] for x in range(1000, 1366)}
    last_right = max(x for x, side in sides.items() if side == SIDES[0])
    flipped = place(State.MOVE, "Move to drag", 1.0, pointer, (last_right + 1, y))[2]
    assert flipped == (-1, 1)
    # Coming back a little keeps the flipped side; it takes some room to spare to go back.
    assert place(State.MOVE, "Move to drag", 1.0, pointer, (last_right - 2, y), side=flipped)[2] == flipped
    assert place(State.MOVE, "Move to drag", 1.0, pointer, (last_right - STAY - 1, y), side=flipped)[2] == SIDES[0]


@pytest.mark.parametrize("scale", [1.0, 1.25, 2.0])
def test_a_short_message_is_one_line_level_with_the_dot(scale):
    for state in (None, State.MOVE):
        picture = pointer_mark(state, "Open your hand to pause", scale)
        assert picture.shape[0] == square(scale)
        assert (picture[:, :, 3] == 255).any() and picture[0, 0, 3] < 128  # round ends


@pytest.mark.parametrize("scale", [1.0, 1.25, 2.0])
def test_a_long_message_takes_two_lines_instead_of_a_wide_one(scale):
    for text in (LONG, SIXTY):
        picture = pointer_mark(State.MOVE, text, scale)
        assert picture.shape[0] > square(scale) * 1.5
        assert picture.shape[1] <= (TEXT_WIDTH + AFTER_DOT + PAD) * scale + 2


def test_the_dot_is_in_the_corner_nearest_the_pointer():
    size = square(1.0)
    for side in SIDES:
        picture = pointer_mark_at(State.MOVE, LONG, 1.0, side)
        x = size // 2 if side[0] > 0 else picture.shape[1] - size + size // 2
        y = size // 2 if side[1] > 0 else picture.shape[0] - size + size // 2
        assert np.abs(picture[y, x, :3].astype(int) - TEAL).max() < 30, side


def test_words_sit_at_the_same_height_whatever_their_letters():
    def top_of_words(text):
        picture = pointer_mark(None, text, 1.0)
        words = picture[:, :, :3].min(axis=2) > 160
        return np.nonzero(words.any(axis=1))[0].min()

    assert top_of_words("Wisp is on") == top_of_words("Wisp is ON")
    assert top_of_words("Hello") == top_of_words("Hello gyp")


def test_every_look_has_a_shape_or_colour_of_its_own_and_fits_its_square():
    pictures = [pointer_mark(state, None, 2.0) for state in STATES]
    for i, one in enumerate(pictures):
        assert one[0].max() == one[-1].max() == one[:, 0].max() == one[:, -1].max() == 0
        assert all(np.abs(one.astype(int) - other).max() > 100 for other in pictures[:i])


def test_nothing_is_drawn_without_a_hand_or_message():
    for state in (None, State.NO_HAND, State.ARMING, State.LOST):
        assert pointer_mark(state, None) is None
        assert pointer_mark(state, "") is None


@pytest.mark.parametrize("scale", [1.0, 1.25, 2.0])
def test_drawing_is_quick(scale):
    pointer_mark(State.PAUSED, SIXTY, scale)
    took = []
    for _ in range(5):
        start = time.perf_counter()
        for side in SIDES:
            picture = pointer_mark_at(State.PAUSED, SIXTY, scale, side)
        took.append((time.perf_counter() - start) / len(SIDES))
    assert picture.dtype == np.uint8 and picture.shape[2] == 4
    assert statistics.median(took) < 0.010
