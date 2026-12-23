"""A small log of errors, because Wisp.exe has no console to show them.

It lies next to the settings and holds errors, camera events and starts. Never hand
positions, pictures or what the person does.
"""

import logging
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler

BYTES = 200_000  # then a new file begins, and one older file is kept

_logger = logging.getLogger("wisp")
_logger.propagate = False
_logger.addHandler(logging.NullHandler())
_running = None  # the file handler and the hooks from before


def start(folder):
    """Write to wisp.log in this folder, and catch errors that would otherwise end a thread silently."""
    global _running
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "wisp.log"
    handler = RotatingFileHandler(path, maxBytes=BYTES, backupCount=1, encoding="utf-8", delay=True)
    handler.setFormatter(logging.Formatter("%(asctime)s %(threadName)s: %(message)s"))
    _logger.setLevel(logging.INFO)
    _logger.addHandler(handler)
    _running = handler, sys.excepthook, threading.excepthook
    sys.excepthook = lambda kind, value, trace: _uncaught("Wisp", kind, value, trace)
    threading.excepthook = lambda a: _uncaught(a.thread.name if a.thread else "?", a.exc_type, a.exc_value, a.exc_traceback)
    return path


def stop():
    global _running
    if _running is not None:
        handler, sys.excepthook, threading.excepthook = _running
        _logger.removeHandler(handler)
        handler.close()
        _running = None


def note(text):
    _logger.info(text)


def error(what):
    """Write down the error being handled right now, and what Wisp was doing."""
    _logger.error(what, exc_info=sys.exc_info()[0] is not None)
    if _running is None and sys.stderr is not None:  # for example with --debug
        print(what, file=sys.stderr)
        traceback.print_exc()


def _uncaught(where, kind, value, trace):
    _logger.error("%s ended with an error", where, exc_info=(kind, value, trace))
