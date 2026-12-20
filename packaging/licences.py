"""Copies the licence of everything in the packaged app into one folder. Usage: licences.py FOLDER"""

import shutil
import sys
import sysconfig
from importlib.metadata import distributions
from pathlib import Path

ROOT = Path(__file__).parent.parent
NOT_INCLUDED = {"pytest", "pyinstaller", "pyinstaller-hooks-contrib", "pluggy", "iniconfig", "altgraph", "pefile", "pywin32-ctypes", "setuptools", "pip", "wheel"}  # fmt: skip
WORDS = ("licen", "copying", "notice", "third_party", "thirdparty")


def main(target):
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "LICENSE", target / "Wisp.txt")
    shutil.copy(ROOT / "CREDITS.md", target / "CREDITS.md")
    for file in (ROOT / "LICENSES").iterdir():
        shutil.copy(file, target)
    shutil.copy(Path(sysconfig.get_paths()["stdlib"]).parent / "LICENSE.txt", target / "Python.txt")
    without = []
    for package in distributions():
        name = package.metadata["Name"]
        if name.lower() in NOT_INCLUDED:
            continue
        files = [f for f in package.files or () if any(w in f.name.lower() for w in WORDS) and f.suffix != ".py"]
        for number, file in enumerate(f for f in files if f.locate().is_file()):
            shutil.copy(file.locate(), target / f"{name}{f'-{number + 1}' if number else ''}.txt")
        if not files:
            without.append(f"{name} ({package.metadata.get('License-Expression') or package.metadata.get('License') or 'unknown'})"[:90])
    print(f"Licences: {len(list(target.iterdir()))} files. Packages without a licence file: {', '.join(without) or 'none'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
