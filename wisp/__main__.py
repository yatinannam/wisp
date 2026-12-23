"""Command line. Without options, python -m wisp starts the app."""

import argparse
import atexit
import statistics
import sys
import time
from contextlib import nullcontext
from dataclasses import replace

from wisp import app, debug, doctor, teach
from wisp.app import hand_model_path
from wisp.setup_session import SetupSession
from wisp.teach_waves import WaveSession
from wisp.camera import Camera, CameraError, choose_camera, list_cameras
from wisp.config import load, save, settings_path
from wisp.control import Controller, DryMouse
from wisp.features import measure as measure_hand
from wisp.hand_model import load_model
from wisp.input_win import DoubleClickTime, Mouse, screens, use_real_pixels
from wisp.pipeline import Pipeline
from wisp.recorder import Recorder, recording_path
from wisp.stats import CpuMeter


def main(argv=None):
    args = parse(argv)
    try:
        if args.doctor:
            return doctor.run()
        if not (args.list_cameras or args.debug or args.teach or args.teach_waves or args.setup or args.measure):
            return app.run(show_window=not args.hidden, updated=args.updated, stay_off=args.off)
        if args.list_cameras:
            for camera in list_cameras():
                print(camera.name + (" (virtual)" if camera.is_virtual else ""))
            return 0
        record_to = recording_path(args.record) if args.record is not None else None
        info = choose_camera(list_cameras(), args.camera)
        camera = Camera(info, args.width, args.height)
        if args.debug:
            run_debug(camera, args, record_to)
        elif args.teach:
            run_teach(camera)
        elif args.teach_waves:
            run_teach_waves(camera)
        elif args.setup:
            run_setup(camera)
        else:
            pipeline = Pipeline(camera)
            try:
                pipeline.start()
                measure(pipeline, info, args.measure, args.settle)
            finally:
                pipeline.stop()
    except (CameraError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


def run_debug(camera, args, record_to):
    use_real_pixels()
    saved, problems = load(settings_path())
    model, model_problem = load_model(hand_model_path())
    for problem in problems + ([model_problem] if model_problem else []):
        print(problem, file=sys.stderr)
    start = replace(saved, hand=args.hand or saved.hand)
    mouse = Mouse() if args.control else DryMouse()
    atexit.register(mouse.release_all)
    controller = Controller(start, mouse, screens(), model)
    recorder = Recorder() if record_to else None

    def on_result(result):
        if recorder:
            recorder.add(result)
        controller.handle(result)

    pipeline = Pipeline(camera, on_result=on_result, idle_after_s=start.idle_after_s)
    with DoubleClickTime(start.double_click_ms) if args.control else nullcontext():
        try:
            pipeline.start()
            debug.show(pipeline, controller)
        finally:
            pipeline.stop()
            controller.stop()
    if recorder:
        recorder.save(record_to)
        print(f"Recorded hand positions to {record_to}")
    print(", ".join(debug.settings_lines(controller.settings)))
    if controller.settings != start:
        save(replace(controller.settings, hand=saved.hand), settings_path())
        print(f"Saved to {settings_path()}")


def run_teach(camera):
    use_real_pixels()
    samples_path = hand_model_path().with_name("hand_samples.npz")
    session = teach.TeachSession(earlier=teach.load_samples(samples_path))

    def on_result(result):
        # The largest, because the tracker sometimes sees a small ghost on the real hand.
        hand = max(result.hands, key=lambda h: measure_hand(h, result.aspect).scale, default=None)
        session.add(result.captured_at, hand, result.aspect)

    if not completed_lesson(camera, session, on_result):
        return
    report = session.finish()
    print(f"Test: right {report.model_right:.0%} of the time. Judging by distance: {report.distance_right:.0%}.")
    if report.model is not None:
        report.model.save(hand_model_path())
        session.save_samples(samples_path)  # a failed session must not spoil later ones
    print(report.message)


def run_teach_waves(camera):
    use_real_pixels()
    settings, _ = load(settings_path())
    session = WaveSession(settings)
    if not completed_lesson(camera, session, session.add):
        return
    print("Working out what fits you. This takes a few seconds.")
    report = session.finish()
    session.save(recording_path("waves"))
    for what, found, asked in report.rows:
        print(f"{what}: {found} of {asked}")
    print(f"Wrong way or extra: {report.wrong}")
    if report.settings != settings:
        save(report.settings, settings_path())
        print(f"Wisp now notices a wave when your fingertips swing {report.settings.flick_distance:.1f} hand sizes.")


def run_setup(camera):
    use_real_pixels()
    settings, _ = load(settings_path())
    session = SetupSession(settings)

    def on_result(result):
        frame = camera.latest() if result.frame_number % 15 == 0 else None
        session.add(result, None if frame is None else float(frame.image[::8, ::8].mean()))

    if not completed_lesson(camera, session, on_result):
        return
    report = session.finish()
    session.save(recording_path("setup"))
    for what, verdict in report.rows:
        print(f"{what}: {verdict}")
    if not session.saw_a_hand:
        print("No hand was seen, so nothing was changed. Run the setup again when you are ready.")
        return
    save(report.settings, settings_path())
    print("Done. Next, teach Wisp your fingers. It takes 90 seconds.")


def completed_lesson(camera, session, on_result):
    pipeline = Pipeline(camera, on_result=on_result)
    try:
        pipeline.start()
        completed = teach.show(pipeline, session)
    finally:
        pipeline.stop()
    if not completed:
        print("Stopped. Nothing was changed.")
    return completed


def parse(argv):
    parser = argparse.ArgumentParser(prog="wisp", description="Control the mouse with one hand.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--doctor", action="store_true", help="check the camera, the speed and the settings")
    action.add_argument("--hidden", action="store_true", help="start the app without opening its window")
    parser.add_argument("--updated", action="store_true", help=argparse.SUPPRESS)  # given by the installer after an update
    parser.add_argument("--off", action="store_true", help="start the app without turning the camera on")
    action.add_argument("--debug", action="store_true", help="show the camera with the tracked hand")
    action.add_argument("--teach", action="store_true", help="teach Wisp your hand, takes about 90 seconds")
    action.add_argument("--setup", action="store_true", help="a guided setup of about a minute")
    action.add_argument("--teach-waves", action="store_true", help="teach Wisp how you wave, takes about a minute")
    action.add_argument("--measure", type=float, metavar="SECONDS", help="print speed, delay and CPU use")
    action.add_argument("--list-cameras", action="store_true", help="print camera names")
    parser.add_argument("--control", action="store_true", help="with --debug: use the real mouse")
    parser.add_argument("--record", metavar="NAME", help="with --debug: save hand positions, never pictures")
    parser.add_argument("--hand", choices=("right", "left", "either"), help="use only this hand")
    parser.add_argument("--camera", metavar="NAME", help="part of the camera's name")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--settle", type=float, default=3.0, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if (args.control or args.record is not None) and not args.debug:
        parser.error("--control and --record only work together with --debug for now")
    return args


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
            delays[bool(result.hands)].append((result.finished_at - result.captured_at) * 1000)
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
