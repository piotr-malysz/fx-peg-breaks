"""Streaming rainflow damage on a price path, known at each point in time without look-ahead."""
import numpy as np


class StreamingRainflow:
    """Four-point rainflow on turning points confirmed by a hysteresis gate.

    A turning point is confirmed once the path has moved `gate` away from it, so a closed cycle is only counted
    at the time it could have been known. Damage at any time = closed cycles + half cycles for the residue,
    including the open leg to the latest value."""

    def __init__(self, gate, ms=(1, 2, 3, 4), r0=0.01, betas=()):
        self.gate, self.ms, self.r0 = gate, ms, r0
        self.betas = betas
        self.stack = []            # confirmed reversals still open (values)
        self.turning = []          # every confirmed reversal, for checks
        self.ext = None            # running extreme of the current leg
        self.dir = 0               # +1 rising leg, -1 falling leg, 0 unknown
        self.last = None
        self.closed = {m: 0.0 for m in ms}
        self.n_closed = 0
        self.closed_ranges = []    # in closing order, for the sequence variant
        self.closed_at = []        # update count at which each cycle closed
        self.n_updates = 0
        self.seq = {b: 0.0 for b in betas}
        self.seq_m = None

    def _push(self, v):
        self.turning.append(v)
        s = self.stack
        s.append(v)
        while len(s) >= 4:
            a, b, c, d = s[-4], s[-3], s[-2], s[-1]
            inner = abs(b - c)
            if inner <= abs(a - b) and inner <= abs(c - d):
                self._close(inner)
                del s[-3:-1]
            else:
                break

    def _close(self, r):
        self.n_closed += 1
        self.closed_ranges.append(r)
        self.closed_at.append(self.n_updates)
        x = r / self.r0
        for m in self.ms:
            self.closed[m] += x ** m
        if self.seq_m is not None:
            # damage-dependent exponent: a cycle on an already damaged path counts more. Cycle sizes are measured
            # against the gate (>= 1), so a larger exponent always means more damage. Note: the multiplicative form
            # D += d (1 + beta D) is order-free (1 + beta D is a product), so it cannot test sequence effects.
            xs = r / self.gate
            for b in self.betas:
                D = self.seq[b]
                self.seq[b] = D + xs ** (self.seq_m * (1.0 + b * D / (1.0 + D)))

    def update(self, v):
        if self.last is None:
            self._push(v)
        elif self.dir == 0:
            if abs(v - self.stack[-1]) >= self.gate:
                self.dir, self.ext = (1 if v > self.stack[-1] else -1), v
        elif self.dir == 1:
            if v > self.ext:
                self.ext = v
            elif self.ext - v >= self.gate:
                self._push(self.ext)
                self.dir, self.ext = -1, v
        else:
            if v < self.ext:
                self.ext = v
            elif v - self.ext >= self.gate:
                self._push(self.ext)
                self.dir, self.ext = 1, v
        self.last = v
        self.n_updates += 1

    def residue_ranges(self):
        pts = list(self.stack)
        if self.last is not None and (not pts or self.last != pts[-1]):
            pts.append(self.last)
        return np.abs(np.diff(pts)) if len(pts) > 1 else np.array([])

    def damage(self):
        res = self.residue_ranges() / self.r0
        return {m: self.closed[m] + 0.5 * float(np.sum(res ** m)) for m in self.ms}


def batch_damage(path, gate, m, r0=0.01):
    """Reference: the same gate, then the rainflow package (ASTM E1049) on the turning points."""
    import rainflow
    sr = StreamingRainflow(gate, ms=(m,), r0=r0)
    for v in path:
        sr.update(v)
    tp = list(sr.turning)
    if sr.last is not None and sr.last != tp[-1]:
        tp.append(sr.last)
    full = sorted(r for r, _, c, _, _ in rainflow.extract_cycles(tp) if c == 1.0)
    half = [r for r, _, c, _, _ in rainflow.extract_cycles(tp) if c == 0.5]
    tot = sum((r / r0) ** m for r in full) + 0.5 * sum((r / r0) ** m for r in half)
    return tot, sr.damage()[m], full, sorted(sr.closed_ranges)


def window_damage(sr, since_update, ms=(1, 2)):
    """Damage of cycles closed after update `since_update` (a rolling window, i.e. full healing of older cycles),
    plus the current residue."""
    at = np.asarray(sr.closed_at)
    rr = np.asarray(sr.closed_ranges)
    keep = rr[at > since_update] / sr.r0
    res = sr.residue_ranges() / sr.r0
    return {m: float(np.sum(keep ** m) + 0.5 * np.sum(res ** m)) for m in ms}
