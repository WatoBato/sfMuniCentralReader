from sfMuniCentralReader.events import stopEvents


def frame(ts, fill='white', doors=False, platform='PO', x=958.0, car='W2042', line='KK', track='top', extra=()):
    trains = [{'track': track, 'x': x, 'platform': platform, 'fill': fill, 'doors': doors, 'car': car, 'line': line}]
    return {'ts': ts, 'trains': trains + list(extra)}


def dwellFrames(t0=1000):
    # approaching -> teal (just stopped) -> black box (doors open) x3 -> white (doors closed) -> gone
    return [
        frame(t0, platform=None, x=900),
        frame(t0 + 5, fill='teal'),
        frame(t0 + 10, doors=True),
        frame(t0 + 15, doors=True),
        frame(t0 + 20, doors=True),
        frame(t0 + 25),
        frame(t0 + 30, platform=None, x=1010),
    ]


def testArrivalIsFirstTealDepartureIsLastBlackBox():
    [e] = stopEvents(dwellFrames())
    assert e['stopId'] == 'POL'
    assert e['car'] == 'W2042' and e['line'] == 'KK'
    assert e['arr'] == 1005 and e['arrFromTeal']
    assert e['dep'] == 1020
    assert not e['arrCensored'] and not e['depCensored']


def testBottomTrackIsRightSide():
    fr = [dict(f, trains=[dict(t, track='bottom') for t in f['trains']]) for f in dwellFrames()]
    assert stopEvents(fr)[0]['stopId'] == 'POR'


def testNoTealFallsBackToFirstBlackBox():
    fr = [f for f in dwellFrames() if f['ts'] != 1005]
    [e] = stopEvents(fr)
    assert e['arr'] == 1010 and not e['arrFromTeal']


def testVisitWithoutDoorsIsNotAStop():
    fr = [frame(1000 + 5 * i) for i in range(4)]
    assert stopEvents(fr) == []


def testCollectionStartingMidDwellIsCensored():
    [e] = stopEvents(dwellFrames()[3:])
    assert e['arrCensored'] and not e['depCensored']


def testMissingFrameAfterDepartureIsCensored():
    [e] = stopEvents(dwellFrames()[:5])
    assert e['depCensored']


def testTwoTrainsStayApart():
    other = {'track': 'top', 'x': 1040.0, 'platform': 'MO', 'fill': 'white', 'doors': True, 'car': 'D2017', 'line': 'NN'}
    fr = [dict(f, trains=f['trains'] + [other]) for f in dwellFrames()]
    cars = sorted(e['car'] for e in stopEvents(fr))
    assert cars == ['D2017', 'W2042']
