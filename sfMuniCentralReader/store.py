"""Files on disk, one set per Muni service day:

  <data>/frames/2026-12-15.jsonl        one line per board frame: {"ts": ..., "trains": [...]}
  <data>/images/2026-12-15/<ts>.jpg     raw board images (only with --images)
  <data>/events/2026-12-15.jsonl        stop events read from the frames
  <data>/export/stopEvents-20261215.csv Headways stop_events rows
  <data>/export/board-20261215.csv      every stop event, before the GTFS join
"""
import json
import os
from .match import serviceDate


class Store:
    def __init__(self, root):
        self.root = root

    def path(self, *parts):
        p = os.path.join(self.root, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def framesPath(self, date):
        return self.path('frames', f'{date}.jsonl')

    def addFrame(self, ts, trains, image=None):
        date = serviceDate(ts)
        with open(self.framesPath(date), 'a') as f:
            f.write(json.dumps({'ts': ts, 'trains': trains}, separators=(',', ':')) + '\n')
        if image is not None:
            with open(self.path('images', date, f'{ts}.jpg'), 'wb') as f:
                f.write(image)
        return date

    def frames(self, date):
        p = self.framesPath(date)
        if not os.path.exists(p):
            return []
        byTs = {}
        with open(p) as f:
            for line in f:
                if line.strip():
                    fr = json.loads(line)
                    byTs[fr['ts']] = fr      # a replayed frame replaces an earlier copy
        return [byTs[t] for t in sorted(byTs)]

    def dates(self):
        d = os.path.join(self.root, 'frames')
        return sorted(n[:-6] for n in os.listdir(d) if n.endswith('.jsonl')) if os.path.isdir(d) else []

    def writeJsonl(self, rows, *parts):
        p = self.path(*parts)
        with open(p, 'w') as f:
            for r in rows:
                f.write(json.dumps(r) + '\n')
        return p
