import email.utils
import pytest
from sfMuniCentralReader.fetcher import BoardFetcher, MIN_INTERVAL


class FakeClock:
    def __init__(self):
        self.now = 1797370000.0

    def __call__(self):
        return self.now

    def sleep(self, s):
        assert s >= 0
        self.now += s


class FakeResponse:
    def __init__(self, ts, body=b'jpeg'):
        self.headers = {'Last-Modified': email.utils.formatdate(ts, usegmt=True),
                        'Date': email.utils.formatdate(ts, usegmt=True)}
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def makeFetcher(interval=5):
    clock = FakeClock()
    calls = []

    def opener(req, timeout):
        calls.append(clock.now)
        # board ticks every 5 s on the 5 s mark
        return FakeResponse(int(clock.now // 5 * 5))

    return BoardFetcher(interval=interval, opener=opener, clock=clock, sleep=clock.sleep), clock, calls


def testIntervalCannotGoBelowFiveSeconds():
    f, clock, calls = makeFetcher(interval=1)
    assert f.interval == MIN_INTERVAL
    for _ in range(5):
        f.fetchOnce()
    gaps = [b - a for a, b in zip(calls, calls[1:])]
    assert min(gaps) >= MIN_INTERVAL


def testFramesUseLastModifiedAndNeverRushTheSite():
    f, clock, calls = makeFetcher()
    got = []
    for ts, body in f.frames(stopAt=clock.now + 60):
        got.append(ts)
    gaps = [b - a for a, b in zip(calls, calls[1:])]
    assert min(gaps) >= MIN_INTERVAL - 1e-9
    assert all(t % 5 == 0 for t in got)
    assert len(got) == len(set(got)) >= 10


def testSameFrameTwiceIsSkipped():
    f, clock, calls = makeFetcher()
    f.opener = lambda req, timeout: FakeResponse(1797370000)
    assert f.fetchOnce() is not None
    assert f.fetchOnce() is None
    assert f.stats['unchanged'] == 1


def testErrorsBackOff():
    f, clock, calls = makeFetcher()

    def broken(req, timeout):
        calls.append(clock.now)
        raise OSError('down')

    f.opener = broken
    assert list(f.frames(stopAt=clock.now + 120)) == []
    gaps = [b - a for a, b in zip(calls, calls[1:])]
    assert gaps[0] >= 10 and gaps == sorted(gaps)
