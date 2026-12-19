import pytest

from wisp.stats import CpuMeter, DelayMeter, RateMeter, low_light_warning


def ticked(fps, seconds):
    meter = RateMeter(window_s=2.0)
    for i in range(int(fps * seconds) + 1):
        meter.tick(i / fps)
    return meter


@pytest.mark.parametrize("fps", [15, 30])
def test_rate_matches_a_steady_camera(fps):
    assert ticked(fps, 5).rate(5.0) == pytest.approx(fps, abs=0.5)


def test_rate_is_right_before_the_window_has_filled():
    assert ticked(30, 0.5).rate(0.5) == pytest.approx(30, abs=0.5)


def test_rate_falls_to_zero_when_the_camera_stalls():
    meter = ticked(30, 5)
    assert 0 < meter.rate(6.0) < 20
    assert meter.rate(7.1) == 0


def test_rate_is_zero_without_frames():
    assert RateMeter().rate(1.0) == 0


def test_empty_delay_meter_has_no_values():
    meter = DelayMeter()
    assert meter.median() is None
    assert meter.p95() is None


def test_delay_meter_reports_median_and_p95():
    meter = DelayMeter()
    for ms in range(1, 101):
        meter.add(ms)
    assert meter.median() == pytest.approx(50.5)
    assert meter.p95() == pytest.approx(95, abs=1)


def test_delay_meter_forgets_old_values():
    meter = DelayMeter(size=10)
    for ms in [500] * 10 + [20] * 10:
        meter.add(ms)
    assert meter.p95() == 20


def test_cpu_is_a_share_of_the_whole_processor():
    wall, cpu = iter([0.0, 1.0, 2.0]), iter([5.0, 6.0, 6.0])
    meter = CpuMeter(clock=lambda: next(wall), cpu_clock=lambda: next(cpu), threads=14)
    assert meter.percent() == pytest.approx(7.14, abs=0.01)
    assert meter.percent() == 0


def test_low_light_warning_names_the_frame_rate():
    assert "15" in low_light_warning(camera_fps=15.2, running_s=5)


def test_no_low_light_warning_at_full_speed_or_while_starting():
    assert low_light_warning(camera_fps=29.7, running_s=5) is None
    assert low_light_warning(camera_fps=10, running_s=1) is None


def test_a_frozen_camera_is_not_blamed_on_the_light():
    message = low_light_warning(camera_fps=0, running_s=5)
    assert "stopped" in message
    assert "light" not in message
