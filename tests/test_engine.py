import threading
import time

import pytest

from wisp.camera import CameraError
from wisp.config import Settings
from wisp.control import DryMouse
from wisp.engine import Engine
from wisp.gestures import State


class FakePipeline:
    made = []
    open_error = None
    slow = 0.0

    def __init__(self, camera, on_result=None, idle_after_s=0):
        self.camera, self.on_result, self.running = camera, on_result, False
        FakePipeline.made.append(self)

    def start(self):
        time.sleep(FakePipeline.slow)
        if FakePipeline.open_error:
            raise FakePipeline.open_error
        self.running = True

    def stop(self):
        self.running = False

    def snapshot(self):
        return None


class FakeClicks:
    """Stands in for DoubleClickTime."""

    active = 0

    def __init__(self, ms):
        pass

    def __enter__(self):
        FakeClicks.active += 1

    def __exit__(self, *_):
        FakeClicks.active -= 1


@pytest.fixture
def engine():
    FakePipeline.made, FakePipeline.open_error, FakePipeline.slow, FakeClicks.active = [], None, 0.0, 0
    made = Engine(
        Settings(), open_camera=lambda settings: f"camera {settings.camera}", mouse=DryMouse(), screens=[],
        pipeline=FakePipeline, double_clicks=FakeClicks,
    )  # fmt: skip
    yield made
    made.quit()


def wait(condition, seconds=2):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "took too long"
        time.sleep(0.005)


def running():
    return [p for p in FakePipeline.made if p.running]


def test_it_starts_switched_off(engine):
    assert engine.status == "off"
    assert FakePipeline.made == []


def test_on_and_off(engine):
    engine.turn_on()
    wait(lambda: engine.status == "on")
    assert len(running()) == 1
    assert FakeClicks.active == 1
    engine.turn_off()
    assert engine.status == "off"
    wait(lambda: running() == [] and FakeClicks.active == 0)


def test_opening_the_camera_does_not_block_the_caller(engine):
    FakePipeline.slow = 0.3
    began = time.monotonic()
    engine.turn_on()
    assert time.monotonic() - began < 0.1
    assert engine.status == "starting"
    wait(lambda: engine.status == "on")


@pytest.mark.parametrize(("presses", "ends"), [(2, "off"), (5, "on"), (8, "off")])
def test_many_quick_presses_end_in_the_right_state(engine, presses, ends):
    FakePipeline.slow = 0.02
    for _ in range(presses):
        engine.toggle()
    wait(lambda: engine.status == ends)
    time.sleep(0.15)
    assert engine.status == ends
    assert len(running()) == (ends == "on")


def test_a_camera_in_use_is_a_message_and_can_be_tried_again(engine):
    FakePipeline.open_error = CameraError("The camera is in use.")
    engine.turn_on()
    wait(lambda: engine.problem)
    assert engine.problem == "The camera is in use."
    assert engine.status == "off"
    FakePipeline.open_error = None
    engine.turn_on()
    wait(lambda: engine.status == "on")
    assert engine.problem is None


def test_an_unexpected_error_is_also_a_message(engine):
    FakePipeline.open_error = OSError("broken")
    engine.turn_on()
    wait(lambda: engine.problem)
    assert "broken" in engine.problem
    assert FakeClicks.active == 0


def test_turning_off_releases_the_button_at_once_even_if_tracking_hangs(engine):
    engine.turn_on()
    wait(lambda: engine.status == "on")
    engine.mouse.left_down()
    held, done = threading.Event(), threading.Event()

    def hang():
        with engine.controller._lock:  # as if tracking never came back
            held.set()
            done.wait(2)

    threading.Thread(target=hang, daemon=True).start()
    held.wait(1)
    began = time.monotonic()
    engine.turn_off()
    assert time.monotonic() - began < 0.1
    assert not engine.mouse.left_is_down
    done.set()


def test_settings_reach_the_controller_at_once(engine):
    engine.turn_on()
    wait(lambda: engine.status == "on")
    engine.apply(Settings(speed=2.0))
    assert engine.controller.settings.speed == 2.0
    assert len(FakePipeline.made) == 1


def test_another_camera_restarts_tracking(engine):
    engine.turn_on()
    wait(lambda: engine.status == "on")
    engine.apply(Settings(camera="Desk"))
    wait(lambda: len(FakePipeline.made) == 2 and engine.status == "on")
    assert running()[0].camera == "camera Desk"
    assert len(running()) == 1


def test_what_to_show(engine):
    assert engine.state is None
    engine.turn_on()
    wait(lambda: engine.status == "on")
    assert engine.state is State.NO_HAND
    engine.controller.toggle_pause()
    assert engine.state is State.PAUSED
    assert engine.hint is None


def test_changes_are_announced(engine):
    seen = []
    engine.on_change = lambda: seen.append(engine.status)
    engine.turn_on()
    wait(lambda: engine.status == "on")
    engine.turn_off()
    wait(lambda: engine.status == "off")
    assert seen[0] == "starting" and "on" in seen and seen[-1] == "off"


def test_quitting_stops_everything(engine):
    engine.turn_on()
    wait(lambda: engine.status == "on")
    engine.quit()
    assert running() == []
    assert not any(t.name == "wisp-engine" for t in threading.enumerate())
    engine.turn_on()  # too late, and harmless
    time.sleep(0.05)
    assert running() == []


def test_changes_made_while_the_camera_opens_are_not_lost(engine):
    FakePipeline.slow = 0.1
    engine.turn_on()
    wait(lambda: FakePipeline.made)
    engine.apply(Settings(speed=0.5, camera="USB"))
    wait(lambda: engine.status == "on" and engine.controller is not None and running() and running()[0].camera == "camera USB")
    assert engine.controller.settings.speed == 0.5
    assert len(running()) == 1


def test_an_error_while_stopping_does_not_break_the_switch(engine, monkeypatch):
    def explode(self):
        self.running = False
        raise RuntimeError("camera driver")

    engine.turn_on()
    wait(lambda: engine.status == "on")
    monkeypatch.setattr(FakePipeline, "stop", explode)
    engine.turn_off()
    wait(lambda: engine.pipeline is None)
    monkeypatch.undo()
    engine.turn_on()
    wait(lambda: engine.status == "on")
    assert len(running()) == 1 and FakeClicks.active == 1
