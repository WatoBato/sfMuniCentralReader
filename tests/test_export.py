import csv
import io
from sfMuniCentralReader import export

MATCHED = {
    'car': 'W2042', 'line': 'KK', 'stopId': 'POL', 'arr': 1797370000, 'dep': 1797370030,
    'arrCensored': False, 'depCensored': False, 'serviceDate': '2026-12-15', 'route': 'SF:K',
    'tripId': 'SF:12133199_M21', 'gtfsStop': '16995', 'seq': 4, 'call': 4,
    'schedArr': 1797369960, 'schedDep': 1797369960,
}


def testRowFollowsTruthRules():
    [r] = export.headwaysRows([MATCHED], {'SF:12133199_M21': (0, 'SF:9409_M21')})
    assert r['arr'] == 1797370000 - 2 and r['arr_err'] == 3
    assert r['dep'] == 1797370030 + 2 and r['dep_err'] == 3
    assert r['vehicle'] == 'SF:2042'
    assert r['service_date'] == '20261215' and r['agency'] == 'SF' and r['source'] == 'board'
    assert r['dir'] == 0 and r['block'] == 'SF:9409_M21' and r['flags'] == 0


def testUnseenArrivalIsZeroAndFlagged():
    [r] = export.headwaysRows([dict(MATCHED, arrCensored=True)])
    assert r['arr'] == 0 and r['arr_err'] == 0 and r['flags'] == 2
    assert r['dep'] == 1797370032


def testRowWithNeitherTimeIsDropped():
    assert export.headwaysRows([dict(MATCHED, arrCensored=True, depCensored=True)]) == []


def testCsvHeaderMatchesTransitApi():
    text = export.writeCsv(export.headwaysRows([MATCHED]), export.HEADER)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == ['service_date', 'agency', 'route', 'dir', 'trip_id', 'seq', 'stop_id', 'call', 'vehicle', 'block',
                       'run_key', 'arr', 'arr_err', 'dep', 'dep_err', 'source', 'flags', 'sched_arr', 'sched_dep']
    assert len(rows) == 2
