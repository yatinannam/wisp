"""Wisp promises that nothing leaves the computer except the update check. These tests keep that true."""

import ctypes

from wisp import statistics_block


def test_mediapipe_cannot_send_statistics():
    blocked = statistics_block.block()
    # If a new MediaPipe brings other network functions, someone has to look at them first.
    assert blocked == {
        "HttpAddRequestHeadersA", "HttpOpenRequestA", "HttpQueryInfoA", "HttpSendRequestA", "InternetCloseHandle",
        "InternetConnectA", "InternetOpenA", "InternetReadFile", "InternetSetOptionA",
    }  # fmt: skip
    library = statistics_block.library()
    windows = ctypes.WinDLL("wininet")
    for name, slot in statistics_block.network_imports(library).items():
        target = ctypes.c_void_p.from_address(slot).value
        assert target != ctypes.cast(getattr(windows, name), ctypes.c_void_p).value, name
        answer = ctypes.WINFUNCTYPE(ctypes.c_size_t, *[ctypes.c_void_p] * 8)(target)(*range(8))
        assert answer == (0 if name in ("HttpSendRequestA", "HttpQueryInfoA", "InternetReadFile") else 1), name


def test_blocking_twice_is_fine():
    assert statistics_block.block() == statistics_block.block()


def test_mediapipe_has_no_other_way_out():
    network = {"ws2_32.dll", "wsock32.dll", "winhttp.dll", "urlmon.dll", "wininet.dll", "libcurl.dll", "mswsock.dll"}
    assert statistics_block.libraries_used(statistics_block.library()) & network == {"wininet.dll"}


def test_tracking_is_never_started_without_the_block(monkeypatch):
    from wisp import tracker

    order = []
    monkeypatch.setattr(tracker.statistics_block, "block", lambda: order.append("block"))
    monkeypatch.setattr(
        tracker.vision.HandLandmarker, "create_from_options", staticmethod(lambda options: order.append("track"))
    )
    tracker.Tracker(lambda result: None)
    assert order == ["block", "track"]
