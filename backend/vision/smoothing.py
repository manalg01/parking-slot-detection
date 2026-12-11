"""Frame-to-frame debounce: a slot's state only changes after the new raw value
holds for N consecutive frames, so a person or a passing shadow cannot flip it."""


class Debouncer:
    def __init__(self, n=5):
        self.n, self.state, self.count = n, {}, {}

    def update(self, raw):
        """Feed one frame of raw detections; return slot ids whose stable state changed.

        The first time a slot is seen it is reported as changed (its initial state).
        """
        changed = []
        for r in raw:
            sid, occ = r["id"], r["occupied"]
            if sid not in self.state:
                self.state[sid], self.count[sid] = occ, 0
                changed.append(sid)
            elif occ != self.state[sid]:
                self.count[sid] += 1
                if self.count[sid] >= self.n:
                    self.state[sid], self.count[sid] = occ, 0
                    changed.append(sid)
            else:
                self.count[sid] = 0
        return changed
