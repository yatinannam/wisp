"""Debug window: the live camera with the hand and the numbers drawn on it."""

import cv2
import numpy as np

from wisp.config import Settings
from wisp.control import adjust
from wisp.window import SmoothDrag

TITLE = "Wisp debug"
ESC = 27
WIDEST = 800  # pixels
BONES = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
)  # fmt: skip
BONE_COLOUR, JOINT_COLOUR, TEXT_COLOUR = (200, 160, 60), (60, 220, 255), (255, 255, 255)


def draw(image, result, lines):
    """A mirrored copy of `image`, small enough for the window, with the hand and text on it."""
    scale = min(1, WIDEST / image.shape[1])
    shown = cv2.flip(cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA), 1)
    height, width = shown.shape[:2]
    for hand in result.hands if result else ():
        # Keep far-off points near the frame so OpenCV's integers cannot overflow.
        xy = np.clip(hand.points[:, :2], -1, 2)
        pixels = [(int((1 - x) * width), int(y * height)) for x, y in xy]
        for a, b in BONES:
            cv2.line(shown, pixels[a], pixels[b], BONE_COLOUR, 2, cv2.LINE_AA)
        for point in pixels:
            cv2.circle(shown, point, 4, JOINT_COLOUR, -1, cv2.LINE_AA)
    if lines:
        scale = max(0.5, height / 900)
        step = int(34 * scale)
        panel = shown[: step * len(lines) + step // 2]
        panel[:] = panel // 3
        for i, line in enumerate(lines, 1):
            cv2.putText(
                shown, line, (step // 2, step * i), cv2.FONT_HERSHEY_SIMPLEX, scale, TEXT_COLOUR, 1, cv2.LINE_AA
            )
    return shown


def describe(snap):
    """The numbers in a snapshot, one line each."""
    delay = "no results yet" if snap.delay_ms is None else f"{snap.delay_ms:.0f} ms, p95 {snap.delay_p95_ms:.0f} ms"
    hands = ", ".join(f"{h.handedness} {h.score:.2f}" for h in snap.result.hands) if snap.result else ""
    lines = [
        f"Camera: {snap.camera_fps:.1f} FPS ({snap.camera_status})",
        f"Tracking: {snap.tracking_fps:.1f} FPS" + (" (resting until a hand appears)" if snap.idle else ""),
        f"Delay: {delay}",
        f"CPU: {snap.cpu_percent:.1f}%",
        f"Hands: {hands or 'none'}",
    ]
    return lines + ([snap.warning] if snap.warning else [])


def describe_control(controller):
    """What Wisp is doing and which keys tune it."""
    doing = f"Wisp: {controller.state.value}"
    if controller.last_action:
        doing += f" (last: {controller.last_action})"
    fingers = "from your training" if controller.model else "by distance. Run --teach to improve this"
    lines = [doing, f"Index or middle finger: {fingers}", *settings_lines(controller.settings)]
    return lines + ([controller.notice] if controller.notice else [])


def settings_lines(s):
    glide = "on" if s.glide else "off"
    points = s.pointer == "finger"
    speed, how = (s.finger_speed, f"with the index finger (i), its {s.finger_point} (u)") if points else (s.speed, "with a pinch (i)")
    return [
        f"Pointer {how}",
        f"Speed {speed:.2f} (+ -), steadiness {Settings.min_cutoff / s.min_cutoff:.2f} (] [), tap {s.tap_max_ms:.0f} ms (. ,)",
        f"Scroll speed {s.scroll_speed:.2f} (9 0)",
        f"Glide {glide} (g), follows {s.anchor} (k), reset (r), pause (p)",
    ]


def show(pipeline, controller):
    """Run the window until Esc, Q or its close button."""
    cv2.namedWindow(TITLE, cv2.WINDOW_AUTOSIZE)
    try:
        cv2.setWindowProperty(TITLE, cv2.WND_PROP_TOPMOST, 1)
        dragging = SmoothDrag(TITLE)  # noqa: F841, must stay alive while the window is open
        while True:
            snap = pipeline.snapshot()
            if snap.frame is not None:
                lines = describe(snap) + describe_control(controller)
                cv2.imshow(TITLE, draw(snap.frame.image, snap.result, lines))
            key = cv2.waitKey(15) & 0xFF
            if key in (ESC, ord("q")):
                return
            if key == ord("p"):
                controller.toggle_pause()
            controller.apply(adjust(controller.settings, chr(key)))
            if cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1 and snap.frame is not None:
                return
    finally:
        cv2.destroyAllWindows()
