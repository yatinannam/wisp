"""Learns to tell an index finger pinch from a middle finger pinch on one person's hand.

Distances in the picture are misleading when the hand is side-on. This looks at the
shape of the whole hand in 3D instead, with a small neural network that is trained
on this computer in a few seconds. It needs nothing but NumPy.

The hand measurements come from Mausely (MIT), see CREDITS.md. They do not change
when the hand turns, moves, or is the other hand.
"""

import zipfile
from dataclasses import dataclass

import numpy as np

VERSION = 1
TIPS = (4, 8, 12, 16, 20)
FINGERS = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (0, 9, 10, 11, 12), (0, 13, 14, 15, 16), (0, 17, 18, 19, 20))
DIRECTIONS = ((1, 4), (5, 8), (9, 12), (13, 16), (17, 20))
PALM = [0, 5, 9, 13, 17]
HIDDEN = 32


def shape_of(points):
    """81 measurements for each hand. `points` has shape (hands, 21, 3)."""
    p = np.asarray(points, float)
    wrist = p[:, 0]
    size = np.maximum(np.linalg.norm(p[:, 9] - wrist, axis=1), 1e-9)

    def length(a, b):
        return np.linalg.norm(a - b, axis=1) / size

    columns = [
        _angle(p[:, f[j]] - p[:, f[j - 1]], p[:, f[j + 1]] - p[:, f[j]]) for f in FINGERS for j in (1, 2, 3)
    ]
    columns += [length(p[:, a], p[:, b]) for i, a in enumerate(TIPS) for b in TIPS[i + 1 :]]
    columns += [length(p[:, t], wrist) for t in TIPS]
    centre = p[:, PALM].mean(axis=1)
    columns += [length(p[:, t], centre) for t in TIPS]
    columns += [
        _angle(p[:, b] - p[:, a], p[:, d] - p[:, c]) for (a, b), (c, d) in zip(DIRECTIONS, DIRECTIONS[1:])
    ]
    # Axes fixed to the hand: up runs from wrist to middle knuckle, across from little to index finger.
    up = (p[:, 9] - wrist) / size[:, None]
    across = p[:, 5] - p[:, 17]
    across = across - np.sum(across * up, axis=1, keepdims=True) * up
    across /= np.maximum(np.linalg.norm(across, axis=1, keepdims=True), 1e-12)
    relative = (p - wrist[:, None]) / size[:, None, None]
    columns += list((relative @ across[:, :, None])[:, :, 0].T)
    columns += list((relative @ up[:, :, None])[:, :, 0].T)
    return np.stack(columns, axis=1).astype(np.float32)


def _angle(a, b):
    lengths = np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-12)
    return np.arccos(np.clip(np.sum(a * b, axis=1) / lengths, -1, 1))


@dataclass
class HandModel:
    mean: np.ndarray
    spread: np.ndarray
    weights: list  # [matrix, offsets, matrix, offsets]

    def which(self, points):
        """1 for surely the index finger, -1 for surely the middle finger, one value per hand."""
        x = (shape_of(points) - self.mean) / self.spread
        return np.tanh(_forward(self.weights, x)[1] / 2)

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        unfinished = path.with_suffix(".tmp.npz")
        w1, b1, w2, b2 = self.weights
        np.savez(unfinished, version=VERSION, mean=self.mean, spread=self.spread, w1=w1, b1=b1, w2=w2, b2=b2)
        unfinished.replace(path)


def load_model(path):
    """The saved model, or None. The second value describes a problem, if there is one."""
    try:
        with np.load(path, allow_pickle=False) as d:
            if int(d["version"]) != VERSION:
                return None, "Wisp's hand training is from an older version. Run --teach again."
            model = HandModel(d["mean"], d["spread"], [d[k] for k in ("w1", "b1", "w2", "b2")])
            model.which(np.ones((1, 21, 3)) * np.arange(21)[:, None])  # fails if the shapes do not fit
            return model, None
    except FileNotFoundError:
        return None, None
    except (OSError, ValueError, KeyError, IndexError, TypeError, EOFError, zipfile.BadZipFile):
        return None, "Wisp's hand training could not be read. Run --teach again."


def train(points, is_index, seed=0, rounds=60):
    """Learn from hands with known answers. Takes a few seconds for a few thousand hands."""
    rng = np.random.default_rng(seed)
    is_index = np.asarray(is_index, np.float32)
    points = np.asarray(points, float)
    # Copies with small errors teach it to cope with imperfect tracking.
    size = np.linalg.norm(points[:, 9] - points[:, 0], axis=1)[:, None, None]
    copies = [points] + [points + rng.normal(size=points.shape) * size * s for s in (0.01, 0.02, 0.035)]
    x = np.concatenate([shape_of(c) for c in copies])
    y = np.tile(is_index, len(copies))
    mean, spread = x.mean(axis=0), x.std(axis=0) + 1e-3
    x = (x - mean) / spread

    w = [rng.normal(0, 0.1, (x.shape[1], HIDDEN)), np.zeros(HIDDEN), rng.normal(0, 0.1, HIDDEN), np.zeros(1)]
    w = [a.astype(np.float32) for a in w]
    first, second, step = [np.zeros_like(a) for a in w], [np.zeros_like(a) for a in w], 0
    target = y * 0.9 + 0.05  # not completely sure, so that it stays sensible on unusual hands
    batches = max(1, len(x) // 256)
    for r in range(rounds):
        rate = 0.003 * (1 - r / rounds)
        for batch in np.array_split(rng.permutation(len(x)), batches):
            step += 1
            for i, g in enumerate(_gradients(w, x[batch], target[batch])):
                g = g + 1e-3 * w[i]
                first[i] = 0.9 * first[i] + 0.1 * g
                second[i] = 0.999 * second[i] + 0.001 * g * g
                change = first[i] / (1 - 0.9**step) / (np.sqrt(second[i] / (1 - 0.999**step)) + 1e-8)
                w[i] = w[i] - (rate * change).astype(np.float32)
    return HandModel(mean, spread, w)


def _forward(w, x):
    hidden = np.maximum(x @ w[0] + w[1], 0)
    return hidden, hidden @ w[2] + w[3][0]


def _gradients(w, x, target):
    hidden, out = _forward(w, x)
    error = (1 / (1 + np.exp(-out)) - target) / len(x)
    back = np.outer(error, w[2]) * (hidden > 0)
    return x.T @ back, back.sum(axis=0), hidden.T @ error, np.array([error.sum()])
