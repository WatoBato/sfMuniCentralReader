"""Follow trains across frames and turn platform visits into stop events.

Truth rules (agreed with transit-api):
  arrival   = first frame where the icon is teal at the platform (else the first black-box frame)
  departure = last frame with the black box (doors open) at the platform
"""
import bisect
from collections import Counter

FRAME_SECONDS = 5
MAX_JUMP = 70        # px a train may move between 5 s frames and stay the same train
EXPIRE = 30          # s without a sighting before a track ends
VISIT_GAP = 11       # s gap that still counts as the same platform visit


def track(frames):
    active, done, nextId = [], [], 0
    for fr in frames:
        ts = fr['ts']
        still = []
        for t in active:
            (still if ts - t['lastTs'] <= EXPIRE else done).append(t)
        active = still
        claimed = set()
        for tr in sorted(fr['trains'], key=lambda tr: 'car' not in tr):
            best = None
            if 'car' in tr:
                for t in active:
                    reach = MAX_JUMP * max(1, (ts - t['lastTs']) / FRAME_SECONDS)
                    if id(t) not in claimed and t['track'] == tr['track'] and tr['car'] in t['cars'] and abs(t['x'] - tr['x']) <= reach:
                        best = t
                        break
            if best is None:
                bestDist = MAX_JUMP
                for t in active:
                    if id(t) in claimed or t['track'] != tr['track']:
                        continue
                    if 'car' in tr and t['cars'] and tr['car'] not in t['cars'] and t['cars'].most_common(1)[0][1] >= 3:
                        continue
                    d = abs(t['x'] - tr['x'])
                    if d < bestDist:
                        best, bestDist = t, d
            if best is None:
                best = {'id': nextId, 'track': tr['track'], 'cars': Counter(), 'lines': Counter(), 'obs': []}
                nextId += 1
                active.append(best)
            claimed.add(id(best))
            best['x'] = tr['x']
            best['lastTs'] = ts
            if 'car' in tr:
                best['cars'][tr['car']] += 1
                best['lines'][tr['line']] += 1
            best['obs'].append({'ts': ts, 'platform': tr['platform'], 'fill': tr['fill'], 'doors': tr['doors']})
    return done + active


def visits(t):
    out, cur = [], None
    for o in t['obs']:
        p = o['platform'] if t['track'] in ('top', 'bottom') else None
        if p and cur and cur['platform'] == p and o['ts'] - cur['obs'][-1]['ts'] <= VISIT_GAP:
            cur['obs'].append(o)
        else:
            if cur:
                out.append(cur)
            cur = {'platform': p, 'obs': [o]} if p else None
    if cur:
        out.append(cur)
    return out


def stopEvents(frames):
    """frames: [{'ts': epoch s, 'trains': [...]}] in time order -> list of stop events."""
    frames = sorted(frames, key=lambda f: f['ts'])
    allTs = [f['ts'] for f in frames]
    window = FRAME_SECONDS * 1.5

    def hasFrame(lo, hi):
        i = bisect.bisect_right(allTs, lo)
        return i < len(allTs) and allTs[i] <= hi

    rows = []
    for t in track(frames):
        car = t['cars'].most_common(1)[0][0] if t['cars'] else None
        line = t['lines'].most_common(1)[0][0] if t['lines'] else None
        for v in visits(t):
            obs = v['obs']
            doors = [o['ts'] for o in obs if o['doors']]
            if not doors:
                continue
            teal = [o['ts'] for o in obs if o['fill'] == 'teal']
            first, last = obs[0]['ts'], obs[-1]['ts']
            rows.append({
                'car': car, 'line': line,
                'stopId': v['platform'] + ('L' if t['track'] == 'top' else 'R'),
                'arr': teal[0] if teal else doors[0], 'arrFromTeal': bool(teal), 'dep': doors[-1],
                'firstSeen': first, 'lastSeen': last,
                # No frame just before/after the visit: we may have missed the true arrival/departure.
                'arrCensored': not hasFrame(first - window - 0.001, first - 0.001),
                'depCensored': not hasFrame(last, last + window),
            })
    rows.sort(key=lambda r: (r['arr'], r['stopId']))
    return rows
