import threading

import pytest

from wisp import log


@pytest.fixture
def started(tmp_path):
    file = log.start(tmp_path)
    yield file
    log.stop()


def test_errors_are_written_down(started):
    try:
        raise OSError("camera driver")
    except OSError:
        log.error("While stopping")
    text = started.read_text("utf-8")
    assert "While stopping" in text and "camera driver" in text


def test_an_error_that_ends_a_thread_is_written_down(started):
    def explode():
        raise ValueError("nobody catches this")

    thread = threading.Thread(target=explode, name="wisp-test")
    thread.start()
    thread.join()
    text = started.read_text("utf-8")
    assert "nobody catches this" in text and "wisp-test" in text


def test_the_log_stays_small(started):
    for _ in range(3000):
        log.note("x" * 300)
    files = list(started.parent.iterdir())
    assert len(files) == 2 and sum(f.stat().st_size for f in files) < 450_000


def test_without_a_log_nothing_happens():
    log.note("no file")
    log.error("no file")
