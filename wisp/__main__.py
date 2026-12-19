"""Command line: python -m wisp --debug"""

import argparse
import statistics
import sys
import time

from wisp import debug
from wisp.camera import Camera, CameraError, choose_camera, list_cameras
from wisp.pipeline import Pipeline
from wisp.stats import CpuMeter


def main(argv=None):
    args = parse(argv)
    try:
        if args.list_cameras:
            for camera in list_cameras():
                print(camera.name + (" (virtual)" if camera.is_virtual else ""))
            return 0
        info = choose_camera(list_cameras(), args.camera)
        pipeline = Pipeline(Camera(info, args.width, args.height))
        try:
            pipeline.start()
            if args.debug:
                debug.show(pipeline)
            else:
                measure(pipeline, info, args.measure, args.settle)
        finally:
            pipeline.stop()
    except CameraError as error:
        print(error, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


def parse(argv):
    parser = argparse.ArgumentParser(prog="wisp", description="Control the mouse with one hand.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--debug", action="store_true", help="show the camera with the tracked hand")
    action.add_argument("--measure", type=float, metavar="SECONDS", help="print speed, delay and CPU use")
    action.add_argument("--list-cameras", action="store_true", help="print camera names")
    parser.add_argument("--camera", metavar="NAME", help="part of the camera's name")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--settle", type=float, default=3.0, help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def measure(pipeline, info, seconds, settle_s):
    """Print the numbers after `seconds`. The first `settle_s` are not counted as CPU use."""
    time.sleep(settle_s)
    cpu, last = CpuMeter(), None
    delays = {True: [], False: []}  # with a hand, without a hand
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        result = pipeline.snapshot().result
        if result is not None and result.frame_number != last:
            last = result.frame_number
            delays[result.hand is not None].append((result.finished_at - result.captured_at) * 1000)
        time.sleep(0.005)
    cpu_percent = cpu.percent()
    snap = pipeline.snapshot()
    if snap.frame is not None:
        height, width = snap.frame.image.shape[:2]
        print(f"Camera: {info.name}, {width}x{height}, brightness {snap.frame.image.mean():.0f} of 255")
    print(f"Average CPU: {cpu_percent:.1f}% of the whole processor")
    for has_hand, label in (True, "With a hand"), (False, "Without a hand"):
        values = delays[has_hand]
        delay = f"{statistics.median(values):.0f} ms" if values else "not seen"
        print(f"{label}: {delay} ({len(values)} frames)")
    print("\n".join(debug.describe(snap)))


if __name__ == "__main__":
    sys.exit(main())
