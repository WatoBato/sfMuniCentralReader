"""Join board stop events to GTFS trips using the public transit-api (transitapi.transbay.dev)."""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

API = os.environ.get('TRANSIT_API', 'https://transitapi.transbay.dev')
PACIFIC = ZoneInfo('America/Los_Angeles')
USER_AGENT = 'sfMuniCentralReader/0.1'
# Board platform names, used to find the stop on a trip when we have no stop id.
NAMES = {
    'WE': 'west portal station', 'FH': 'forest hill', 'CA': 'castro station', 'CH': 'church station',
    'VN': 'van ness station', 'CC': 'civic center', 'PO': 'powell', 'MO': 'montgomery', 'EM': 'embarcadero station',
    'CT': 'chinatown', 'US': 'union square', 'YB': 'yerba buena',
}
# Board platform (L = top track, R = bottom track) -> GTFS stop id.
PLATFORM_STOPS = {
    'WEL': '16739', 'WER': '16740', 'FHL': '16993', 'FHR': '15730', 'CAL': '16991', 'CAR': '15728',
    'CHL': '16998', 'CHR': '15726', 'VNL': '16996', 'VNR': '15419', 'CCL': '16997', 'CCR': '15727',
    'POL': '16995', 'POR': '15417', 'MOL': '16994', 'MOR': '15731', 'EML': '17217', 'EMR': '16992',
}


def serviceDate(ts):
    """Muni service day runs until 3 AM Pacific."""
    return (datetime.fromtimestamp(ts, PACIFIC) - timedelta(hours=3)).strftime('%Y-%m-%d')


class TransitApi:
    def __init__(self, cacheDir=None, base=API):
        self.base = base
        self.cacheDir = cacheDir
        if cacheDir:
            os.makedirs(cacheDir, exist_ok=True)

    def get(self, path, maxAge=120):
        fn = None
        if self.cacheDir:
            fn = os.path.join(self.cacheDir, urllib.parse.quote(path, safe='') + '.json')
            if os.path.exists(fn) and time.time() - os.path.getmtime(fn) < maxAge:
                with open(fn) as f:
                    return json.load(f)
        req = urllib.request.Request(self.base + path, headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.load(r)
        if fn:
            with open(fn, 'w') as f:
                json.dump(d, f)
        return d

    def tryGet(self, path, maxAge=120, default=None):
        try:
            return self.get(path, maxAge)
        except Exception:
            return default


class Matcher:
    def __init__(self, api):
        self.api = api
        self.runs, self.trips, self.stops = {}, {}, {}

    def tripsFor(self, car, ts):
        date = serviceDate(ts)
        if (car, date) not in self.runs:
            d = self.api.tryGet(f'/v2/history/vehicles/SF:{car}?date={date}', default={}) or {}
            self.runs[(car, date)] = d.get('runs', [])
        near = [r for r in self.runs[(car, date)] if min(r['start'], r['first']) - 900 <= ts <= max(r['end'], r['last']) + 900]
        return near, date

    def callFor(self, trip, date, platform, ts):
        name, want = NAMES.get(platform[:2]), PLATFORM_STOPS.get(platform)
        if not name and not want:
            return None
        if trip not in self.trips:
            self.trips[trip] = self.api.tryGet(f'/v2/history/trips/{trip}?date={date}')
        t = self.trips[trip]
        if not t:
            return None
        cands = [s for s in t['stops'] if (s['stop'] == want if want else name in s['name'].lower())]
        if not cands:
            return None
        return min(cands, key=lambda s: abs((s['arr'] or s['schedArr'] or ts) - ts))

    def byStop(self, e):
        """Fallback for 2-car trains whose label names the other car: match by line + time at the stop."""
        stop = PLATFORM_STOPS.get(e['stopId'])
        line = (e.get('line') or ' ')[0]
        if not stop or not line.strip():
            return None
        win = (e['arr'] // 600) * 600
        if (stop, win) not in self.stops:
            d = self.api.tryGet(f'/v2/history/stops/{stop}?from={win - 900}&to={win + 1500}', 300, {}) or {}
            self.stops[(stop, win)] = d.get('departures', [])
        cands = [d for d in self.stops[(stop, win)] if d['short'] == line and d['arr']]
        if not cands:
            return None
        d = min(cands, key=lambda d: abs(d['arr'] - e['arr']))
        if abs(d['arr'] - e['arr']) > 60 or any(x is not d and abs(x['arr'] - e['arr']) < 120 for x in cands):
            return None
        return {**e, 'tripId': d['trip'], 'route': d['route'], 'serviceDate': d['date'], 'gtfsStop': d['stop'],
                'seq': d['seq'], 'call': d['call'], 'schedArr': d['schedArr'], 'schedDep': d['schedDep'], 'matchedBy': 'stop'}

    def match(self, events):
        out = []
        for e in events:
            car = (e.get('car') or '')[1:]
            if not car.isdigit():
                continue
            cands, date = self.tripsFor(car, e['arr'])
            best = None
            for run in cands:
                s = self.callFor(run['trip'], date, e['stopId'], e['arr'])
                if s:
                    d = abs((s['arr'] or s['dep'] or s['schedArr']) - e['arr'])
                    if best is None or d < best[0]:
                        best = (d, run, s)
            if not best or best[0] > 900:
                fb = self.byStop(e)
                if fb:
                    out.append(fb)
                continue
            _, run, s = best
            out.append({**e, 'tripId': run['trip'], 'route': run['route'], 'serviceDate': date, 'gtfsStop': s['stop'],
                        'seq': s['seq'], 'call': s['call'], 'schedArr': s['schedArr'], 'schedDep': s['schedDep'], 'matchedBy': 'vehicle'})
        return out

    def directions(self, matched):
        """trip id -> (direction, block) from each route's timetable."""
        out = {}
        for date in sorted({m['serviceDate'] for m in matched}):
            for route in sorted({m['route'] for m in matched}):
                for d in (0, 1):
                    tt = self.api.tryGet(f'/v2/lines/{route}/timetable?date={date}&dir={d}', 3600)
                    for t in (tt or {}).get('trips', []):
                        out[t['trip']] = (d, t.get('block', ''))
        return out
