# PyInstaller recipe. Run it through packaging/build.ps1.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

root = Path(SPECPATH).parent

# wisp/_unused.py provides stand-ins for matplotlib and sounddevice.
UNUSED_PACKAGES = ["matplotlib", "sounddevice", "PIL"]
# Video file support and GPU shaders. Wisp reads a camera and runs on the CPU.
UNUSED_LIBRARIES = ("opencv_videoio_ffmpeg", "dxcompiler")

a = Analysis(
    [str(root / "wisp" / "__main__.py")],
    pathex=[str(root)],
    binaries=collect_dynamic_libs("mediapipe"),
    datas=collect_data_files("mediapipe")
    + collect_data_files("customtkinter")
    + [
        (str(root / "wisp" / "models" / "hand_landmarker.task"), "wisp/models"),
        (str(root / "wisp" / "wisp.ico"), "wisp"),
    ],
    hiddenimports=["mediapipe.tasks.c"] + collect_submodules("mediapipe.tasks.python.vision"),
    excludes=UNUSED_PACKAGES,
)
a.binaries = [b for b in a.binaries if not Path(b[0]).name.startswith(UNUSED_LIBRARIES)]
a.datas = [d for d in a.datas if not Path(d[0]).name.startswith(UNUSED_LIBRARIES)]

exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="wisp", console=True, upx=False,
          icon=str(root / "wisp" / "wisp.ico"))
COLLECT(exe, a.binaries, a.datas, name="wisp", upx=False)
