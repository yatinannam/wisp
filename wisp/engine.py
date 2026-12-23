"""Turns tracking on and off. Knows nothing about windows, icons or keys.

Opening a camera can take seconds, so that happens on a thread of its own. The
thread compares what is wanted with what is running, which makes any number of
quick key presses end in the right state.
"""

import threading

from wisp import log
from wisp.camera import Camera, CameraError, choose_camera, list_cameras
from wisp.control import Controller
from wisp.input_win import DoubleClickTime, Mouse, screens as find_screens
from wisp.pipeline import Pipeline
from wisp.recorder import LastSeconds

CAMERA_SIZE = (1280, 720)


def open_camera(settings):
    return Camera(choose_camera(list_cameras(), settings.camera or None), *CAMERA_SIZE)


class Engine:
    def __init__(
        self, settings, model=None, open_camera=open_camera, mouse=None, screens=None, pipeline=Pipeline,
        double_clicks=DoubleClickTime,
    ):  # fmt: skip
        self.settings = settings
        self.model = model
        self.mouse = mouse or Mouse()
        self.controller = None
        self.recent = LastSeconds()  # stays after turning off, which people do when something goes wrong
        self.pipeline = None
        self.problem = None  # why it could not start, worded for the person
        self.on_change = lambda: None  # called from any thread
        self._open_camera = open_camera
        self._screens = screens
        self._make_pipeline = pipeline
        self._double_clicks = double_clicks
        self._double_click = None
        self._wanted = self._restart = self._quitting = False
        self._changed = threading.Condition()
        self._thread = threading.Thread(target=self._run, name="wisp-engine", daemon=True)
        self._thread.start()

    @property
    def status(self):
        if self._wanted:
            return "on" if self.pipeline is not None else "starting"
        return "off"

    @property
    def state(self):
        """What the hand is doing, or None while off."""
        controller = self.controller
        return controller.state if controller is not None and self._wanted else None

    @property
    def error(self):
        """Why control of the mouse stopped, or None."""
        controller = self.controller
        return controller.error if controller is not None and self._wanted else None

    @property
    def look(self):
        """What the dot by the pointer shows, or None while off."""
        controller = self.controller
        return controller.look if controller is not None and self._wanted else None

    @property
    def hint(self):
        controller = self.controller
        return controller.hint if controller is not None and self._wanted else None

    @property
    def ignored_side(self):
        """"left" or "right" while only a hand that is switched off can be seen."""
        controller = self.controller
        return controller.ignored_side if controller is not None and self._wanted else None

    def turn_on(self):
        with self._changed:
            if self._quitting or self._wanted:
                return
            self._wanted, self.problem = True, None
            self._changed.notify()
        self.on_change()

    def turn_off(self):
        # Before anything that could wait: this must work even if tracking hangs.
        self._wanted = False
        self.mouse.release_all()
        with self._changed:
            self._changed.notify()
        self.on_change()

    def toggle(self):
        if self._wanted:
            self.turn_off()
        else:
            self.turn_on()

    def apply(self, settings):
        needs_restart = settings.camera != self.settings.camera
        self.settings = settings
        controller = self.controller
        if controller is not None:
            controller.apply(settings)
        if needs_restart:
            self.restart()

    def restart(self):
        """Open the camera again if it is in use, for example after choosing another one."""
        with self._changed:
            self._restart = self.pipeline is not None
            self._changed.notify()

    def quit(self):
        self._wanted, self._quitting = False, True
        self.mouse.release_all()
        with self._changed:
            self._changed.notify()
        self._thread.join(timeout=5)

    def _run(self):
        while True:
            with self._changed:
                self._changed.wait_for(
                    lambda: self._quitting or self._restart or self._wanted != (self.pipeline is not None)
                )
            if self.pipeline is not None and (self._restart or not self._wanted):
                self._restart = False
                self._stop()
            elif self._wanted and not self._quitting:
                self._start()
            elif self._quitting:
                return
            self.on_change()

    def _start(self):
        pipeline = controller = None
        settings = self.settings  # they can change while the camera opens
        double_click = self._double_clicks(settings.double_click_ms)
        try:
            controller = Controller(settings, self.mouse, self._screens or find_screens, self.model, recent=self.recent)
            pipeline = self._make_pipeline(
                self._open_camera(settings), on_result=controller.handle, idle_after_s=settings.idle_after_s
            )
            pipeline.start()
            double_click.__enter__()
        except Exception as error:
            if not isinstance(error, CameraError):
                log.error("Wisp could not start")
            if pipeline is not None:
                self._quietly(pipeline.stop)
            if controller is not None:
                controller.stop()
            self.problem = str(error) or type(error).__name__
            self._wanted = False
            return
        self._double_click = double_click
        self.controller, self.pipeline = controller, pipeline
        if self.settings != settings:
            controller.apply(self.settings)
            self._restart = self.settings.camera != settings.camera

    def _stop(self):
        controller, pipeline = self.controller, self.pipeline
        # One of these failing must not leave the switch and the hotkey without effect.
        for step in (controller.stop, pipeline.stop, lambda: self._double_click.__exit__(None, None, None)):
            self._quietly(step)
        self.controller = self.pipeline = None

    @staticmethod
    def _quietly(step):
        try:
            step()
        except Exception:
            log.error("Turning off")
