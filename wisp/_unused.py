"""Stand-ins for packages MediaPipe imports but hand tracking never uses.

Loading the real ones adds seconds to startup and tens of megabytes to the
packaged app. Leaving them out without a stand-in makes the import fail.
"""

import sys
from types import ModuleType

UNUSED = ("matplotlib", "matplotlib.pyplot", "sounddevice")


def skip_unused_modules():
    for name in UNUSED:
        if name in sys.modules:
            continue
        module = sys.modules[name] = ModuleType(name)
        parent, _, child = name.rpartition(".")
        if parent:
            setattr(sys.modules[parent], child, module)
