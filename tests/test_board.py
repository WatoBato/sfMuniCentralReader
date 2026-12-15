"""Checks against real board frames saved on Dec 15, 2026 (18:27 to 18:32 UTC)."""
import json
import os
from sfMuniCentralReader import parseFrame, stopEvents

FIX = os.path.join(os.path.dirname(__file__), 'fixtures')


def testReadsTrainLabelsAndDoors():
    trains = parseFrame(os.path.join(FIX, '1797359243.jpg'))
    seen = {(t['car'], t['line'], t['track'], t['platform']) for t in trains if 'car' in t}
    # Read by eye from the same image.
    for want in [('W2197', 'MM', 'top', 'CH'), ('W2057', 'KK', 'top', 'VN'), ('D2017', 'NN', 'top', 'PO'),
                 ('W2172', 'LL', 'top', 'MO'), ('M2009', 'KK', 'bottom', 'CH'), ('M2050', 'KK', 'bottom', 'EM'),
                 ('M2132', 'J', 'bottom', None), ('M2140', 'MM', 'bottom', None)]:
        assert want in seen
    [m2009] = [t for t in trains if t.get('car') == 'M2009']
    assert m2009['doors']          # black box: doors open at Church outbound


def testParseAcceptsBytes():
    with open(os.path.join(FIX, '1797359248.jpg'), 'rb') as f:
        assert len(parseFrame(f.read())) >= 15


def testFiveMinutesOfFramesGiveStopEvents():
    with open(os.path.join(FIX, 'frames-2026-12-15.jsonl')) as f:
        frames = [json.loads(l) for l in f]
    assert len(frames) == 60
    events = stopEvents(frames)
    assert len(events) >= 30
    full = [e for e in events if not e['arrCensored'] and not e['depCensored'] and e['car']]
    assert len(full) >= 10
    for e in full:
        assert 0 <= e['dep'] - e['arr'] <= 300
        assert e['dep'] % 5 == e['arr'] % 5          # both land on the board's 5 s ticks
