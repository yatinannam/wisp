import numpy as np
import pytest

from wisp.stats import CpuMeter, DelayMeter, RateMeter, SteadyClock, low_light_warning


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


def steady(arrivals):
    clock = SteadyClock()
    return np.array([clock(a) for a in arrivals])


def clumped(seconds, rng=np.random.default_rng(3)):
    """Arrival times as recorded on the target laptop: 48, 48 and 2 ms apart."""
    true = np.arange(0, seconds, 1 / 30)
    late = np.array([0.000, 0.015, 0.030])[np.arange(len(true)) % 3]
    return true, true + late + rng.uniform(0, 0.003, len(true))


def test_clumped_frames_get_even_times():
    _, arrivals = clumped(10)
    gaps = np.diff(steady(arrivals))[60:]
    assert np.diff(arrivals)[60:].std() > 0.015
    assert gaps.std() < 0.003
    assert gaps.mean() == pytest.approx(1 / 30, abs=0.0005)


def test_steady_times_always_increase_and_never_run_ahead():
    _, arrivals = clumped(10)
    times = steady(arrivals)
    assert (np.diff(times) > 0).all()
    assert (times <= arrivals + 1e-9).all()
    assert (arrivals - times).max() < 0.06


def test_a_change_of_frame_rate_is_followed():
    arrivals = np.r_[np.arange(0, 5, 1 / 30), np.arange(5, 12, 1 / 15)]
    times = steady(arrivals)
    assert np.diff(times)[-20:].mean() == pytest.approx(1 / 15, abs=0.002)
    assert (arrivals - times)[-20:].max() < 0.05


def test_a_pause_does_not_leave_the_clock_behind():
    arrivals = np.r_[np.arange(0, 3, 1 / 30), np.arange(5, 8, 1 / 30)]
    times = steady(arrivals)
    after = np.searchsorted(arrivals, 5)
    assert arrivals[after] - times[after] < 0.05
