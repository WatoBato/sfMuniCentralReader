"""Polite fetcher for the MetroLO board image.

The board image changes every 5 s and its Last-Modified header is the board clock to the second.
We never ask more than once per 5 s: in Dec 2026 faster polling was followed by the site going dark.
"""
import email.utils
import logging
import random
import time
import urllib.error
import urllib.request

BOARD_URL = 'http://sfmunicentral.com/sfmunicentral_Snapshot_Objects/Mimic1_A7SE582P.jpg'
MIN_INTERVAL = 5.0
USER_AGENT = 'sfMuniCentralReader/0.1'
log = logging.getLogger(__name__)


def httpTime(value):
    return email.utils.parsedate_to_datetime(value).timestamp() if value else None


class BoardFetcher:
    def __init__(self, url=BOARD_URL, interval=MIN_INTERVAL, timeout=10, lead=1.5,
                 opener=urllib.request.urlopen, clock=time.time, sleep=time.sleep):
        self.url = url
        self.interval = max(float(interval), MIN_INTERVAL)   # hard floor, not configurable below 5 s
        self.timeout = timeout
        self.lead = lead            # how long after a new board frame we ask for it
        self.opener, self.clock, self.sleep = opener, clock, sleep
        self.lastRequest = None
        self.lastModified = None
        self.skew = 0.0             # server clock - local clock
        self.stats = {'requests': 0, 'frames': 0, 'unchanged': 0, 'errors': 0}

    def _wait(self, target):
        floor = self.lastRequest + self.interval if self.lastRequest is not None else 0
        delay = max(target, floor) - self.clock()
        if delay > 0:
            self.sleep(delay)

    def fetchOnce(self):
        """One request. Returns (boardTs, jpegBytes), or None if the board has not changed."""
        self._wait(0)
        self.lastRequest = self.clock()
        self.stats['requests'] += 1
        url = f'{self.url}?nocache={random.random():.12f}'
        req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
        try:
            with self.opener(req, timeout=self.timeout) as r:
                body = r.read()
                modified = httpTime(r.headers.get('Last-Modified'))
                served = httpTime(r.headers.get('Date'))
        except urllib.error.HTTPError as e:
            if e.code == 304:
                self.stats['unchanged'] += 1
                return None
            raise
        if served:
            self.skew = served - self.lastRequest
        ts = int(modified) if modified else int(self.lastRequest + self.skew)
        if ts == self.lastModified:
            self.stats['unchanged'] += 1
            return None
        self.lastModified = ts
        self.stats['frames'] += 1
        return ts, body

    def frames(self, stopAt=None):
        """Yield (boardTs, jpegBytes) for each new board frame until stopAt (epoch s) or forever."""
        backoff = 0
        while stopAt is None or self.clock() < stopAt:
            if backoff:
                self.sleep(backoff)
            elif self.lastModified is not None:
                # Ask just after the board's next 5 s tick, in local time.
                self._wait(self.lastModified + self.interval + self.lead - self.skew)
            try:
                got = self.fetchOnce()
                backoff = 0
            except Exception as e:  # network trouble: back off, up to 5 min
                self.stats['errors'] += 1
                backoff = min(300, max(10, backoff * 2))
                log.warning('fetch failed (%s); retrying in %d s', e, backoff)
                continue
            if got:
                yield got
