"""A page of targets to click, to compare ways of pointing with numbers. Run it while Wisp is on.

    uv run python tools/targets.py pinch     (any name: pinch, finger, mouse)
    uv run python tools/targets.py --results

It only counts clicks in its own window. Results go to %LOCALAPPDATA%\\wisp\\targets, one line per round.
"""

import json
import math
import os
import statistics
import sys
import time
import tkinter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

SIZES = (64, 32, 24)  # pixels, like a large button, an icon and a small button
AROUND = 9  # targets in the ring, visited crosswise so that every move is long
RESULTS = Path(os.environ.get("LOCALAPPDATA", ".")) / "wisp" / "targets" / "rounds.jsonl"
PAPER, INK, TARGET, HIT = "#f3f7f6", "#14201e", "#0b7f74", "#8a4500"


class Round:
    """Which target is next, and how it went. The first target of each size only starts the clock."""

    def __init__(self, middle, radius, sizes=SIZES):
        self.targets = [
            (*_place(middle, radius, i * (AROUND // 2) % AROUND), size) for size in sizes for i in range(AROUND + 1)
        ]
        self.at, self.hits, self._misses, self._since = 0, [], 0, None

    @property
    def target(self):
        return self.targets[self.at] if self.at < len(self.targets) else None

    def click(self, x, y, now):
        """True if it hit the target."""
        left, top, size = self.target
        if math.dist((x, y), (left, top)) > size / 2:
            self._misses += 1
            return False
        if self.at % (AROUND + 1):
            self.hits.append({"size": size, "seconds": round(now - self._since, 3), "misses": self._misses})
        self.at, self._misses, self._since = self.at + 1, 0, now
        return True


def summary(hits):
    """For each size: middle time in seconds, and wrong clicks for every 100 targets."""
    found = {}
    for size in sorted({h["size"] for h in hits}, reverse=True):
        same = [h for h in hits if h["size"] == size]
        found[size] = statistics.median(h["seconds"] for h in same), 100 * sum(h["misses"] for h in same) / len(same)
    return found


def _place(middle, radius, i):
    turn = 2 * math.pi * i / AROUND - math.pi / 2
    return middle[0] + radius * math.cos(turn), middle[1] + radius * math.sin(turn)


def show_results():
    rounds = [json.loads(line) for line in RESULTS.read_text("utf-8").splitlines()] if RESULTS.exists() else []
    for name in sorted({r["name"] for r in rounds}):
        same = [r for r in rounds if r["name"] == name]
        print(f"{name}, {len(same)} rounds")
        for size, (seconds, misses) in summary([h for r in same for h in r["hits"]]).items():
            print(f"  {size:3} px: {seconds:.2f} s, {misses:.0f} wrong clicks per 100 targets")


def play(name):
    from wisp.input_win import use_real_pixels

    use_real_pixels()
    window = tkinter.Tk()
    window.title(f"Targets: {name}")
    window.attributes("-fullscreen", True)
    window.bind("<Escape>", lambda event: window.destroy())
    canvas = tkinter.Canvas(window, bg=PAPER, highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    window.update()
    width, height = window.winfo_width(), window.winfo_height()
    middle = width / 2, height / 2
    turn = Round(middle, height * 0.38)

    def draw(missed=False):
        canvas.delete("all")
        if turn.target is None:
            lines = [f"{size} px: {s:.2f} s, {m:.0f} wrong clicks per 100" for size, (s, m) in summary(turn.hits).items()]
            canvas.create_text(*middle, text="\n".join([f"Done: {name}", "", *lines, "", "Esc closes this"]), fill=INK, font=("Segoe UI", 20))
            return
        words = "Click the green circle to start" if turn.at == 0 else f"{turn.at} of {len(turn.targets) - 1}"
        canvas.create_text(*middle, text=words + "\nEsc stops", fill=INK, font=("Segoe UI", 16), justify="center")
        x, y, size = turn.target
        canvas.create_oval(x - size / 2, y - size / 2, x + size / 2, y + size / 2, fill=HIT if missed else TARGET, outline="")

    def clicked(event):
        if turn.target is None:
            return
        hit = turn.click(event.x, event.y, time.perf_counter())
        if turn.target is None:
            RESULTS.parent.mkdir(parents=True, exist_ok=True)
            with RESULTS.open("a", encoding="utf-8") as file:
                file.write(json.dumps({"name": name, "when": time.strftime("%Y-%m-%d %H:%M"), "hits": turn.hits}) + "\n")
        draw(missed=not hit)

    canvas.bind("<Button-1>", clicked)
    draw()
    window.focus_force()
    window.mainloop()


if __name__ == "__main__":
    if sys.argv[1:] == ["--results"]:
        show_results()
    elif len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        play(sys.argv[1])
    else:
        sys.exit(__doc__)
