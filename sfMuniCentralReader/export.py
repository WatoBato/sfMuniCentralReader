"""Write stop events in the Headways / transit-api stop_events CSV format."""
import csv
import io

HEADER = ['service_date', 'agency', 'route', 'dir', 'trip_id', 'seq', 'stop_id', 'call', 'vehicle', 'block', 'run_key',
          'arr', 'arr_err', 'dep', 'dep_err', 'source', 'flags', 'sched_arr', 'sched_dep']
BOARD_HEADER = ['car', 'line', 'stopId', 'arr', 'dep', 'arrFromTeal', 'arrCensored', 'depCensored', 'firstSeen', 'lastSeen']
HALF_FRAME = 2      # the true moment lies somewhere inside the 5 s frame: shift to its middle
ERR = 3             # seconds of error we claim
FLAG_ARR_UNSEEN = 2


def headwaysRow(m, direction='', block=''):
    arr = 0 if m['arrCensored'] else m['arr'] - HALF_FRAME
    dep = 0 if m['depCensored'] else m['dep'] + HALF_FRAME
    return {
        'service_date': m['serviceDate'].replace('-', ''), 'agency': 'SF', 'route': m['route'], 'dir': direction,
        'trip_id': m['tripId'], 'seq': m['seq'], 'stop_id': m['gtfsStop'], 'call': m['call'],
        'vehicle': 'SF:' + m['car'][1:], 'block': block, 'run_key': '',
        'arr': arr, 'arr_err': ERR if arr else 0, 'dep': dep, 'dep_err': ERR if dep else 0,
        'source': 'board', 'flags': FLAG_ARR_UNSEEN if m['arrCensored'] else 0,
        'sched_arr': m['schedArr'], 'sched_dep': m['schedDep'],
    }


def headwaysRows(matched, directions=None):
    directions = directions or {}
    rows = [headwaysRow(m, *directions.get(m['tripId'], ('', ''))) for m in matched]
    return [r for r in rows if r['arr'] or r['dep']]


def writeCsv(rows, header, path=None):
    buf = open(path, 'w', newline='') if path else io.StringIO()
    w = csv.DictWriter(buf, header, extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    if path:
        buf.close()
        return path
    return buf.getvalue()
