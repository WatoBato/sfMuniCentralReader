"""Command line: collect board frames, read stop events, export to the Headways format."""
import argparse
import glob
import json
import logging
import os
import sys
import time

from . import export
from .events import stopEvents
from .fetcher import BoardFetcher
from .frame import parseFrame
from .match import Matcher, TransitApi, serviceDate
from .store import Store

log = logging.getLogger('sfMuniCentralReader')


def buildDay(store, date, doMatch=True):
    """Frames for one service day -> events jsonl + board CSV + Headways CSV. Returns a summary."""
    events = stopEvents(store.frames(date))
    store.writeJsonl(events, 'events', f'{date}.jsonl')
    compact = date.replace('-', '')
    export.writeCsv(events, export.BOARD_HEADER, store.path('export', f'board-{compact}.csv'))
    summary = {'date': date, 'events': len(events)}
    if doMatch and events:
        matcher = Matcher(TransitApi(os.path.join(store.root, 'apiCache')))
        matched = matcher.match(events)
        rows = export.headwaysRows(matched, matcher.directions(matched))
        summary['csv'] = export.writeCsv(rows, export.HEADER, store.path('export', f'stopEvents-{compact}.csv'))
        summary['rows'] = len(rows)
    return summary


def collect(store, fetcher, hours=None, images=False, every=600, doMatch=True):
    stopAt = time.time() + hours * 3600 if hours else None
    lastBuild = time.time()
    seen = set()
    try:
        for ts, jpeg in fetcher.frames(stopAt):
            try:
                trains = parseFrame(jpeg)
            except Exception as e:
                log.warning('could not read frame %s: %s', ts, e)
                continue
            seen.add(store.addFrame(ts, trains, jpeg if images else None))
            if fetcher.stats['frames'] % 60 == 1:
                log.info('frame %s: %d trains; %s', ts, len(trains), fetcher.stats)
            if every and time.time() - lastBuild >= every:
                for d in sorted(seen):
                    log.info('built %s', buildDay(store, d, doMatch))
                seen = {serviceDate(ts)}
                lastBuild = time.time()
    except KeyboardInterrupt:
        log.info('stopping')
    for d in sorted(seen):
        log.info('built %s', buildDay(store, d, doMatch))


def main(argv=None):
    p = argparse.ArgumentParser(prog='sfMuniCentralReader', description=__doc__)
    p.add_argument('--data', default=os.environ.get('DATA_DIR', 'data'), help='where to keep files (default ./data)')
    sub = p.add_subparsers(dest='cmd', required=True)

    r = sub.add_parser('run', help='collect frames and rebuild events + exports every 10 minutes (the one command)')
    r.add_argument('--hours', type=float, help='stop after this many hours (default: run until stopped)')
    r.add_argument('--images', action='store_true', help='also keep every raw JPEG (~2 GB a day)')
    r.add_argument('--every', type=int, default=600, help='seconds between rebuilds (0 = only at the end)')
    r.add_argument('--no-match', action='store_true', help='skip the GTFS join (no network calls to transit-api)')
    r.add_argument('--interval', type=float, default=5, help='seconds between requests; cannot go below 5')

    b = sub.add_parser('build', help='rebuild events and exports from saved frames')
    b.add_argument('--date', action='append', help='service date YYYY-MM-DD (default: all)')
    b.add_argument('--no-match', action='store_true')

    rp = sub.add_parser('replay', help='read saved JPEGs (named <epoch>.jpg) into frames')
    rp.add_argument('images', nargs='+', help='JPEG files or folders')

    pa = sub.add_parser('parse', help='print the trains on one board image as JSON')
    pa.add_argument('image')

    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s', stream=sys.stderr)
    store = Store(a.data)

    if a.cmd == 'run':
        collect(store, BoardFetcher(interval=a.interval), a.hours, a.images, a.every, not a.no_match)
    elif a.cmd == 'build':
        for d in a.date or store.dates():
            print(json.dumps(buildDay(store, d, not a.no_match)))
    elif a.cmd == 'replay':
        files = []
        for x in a.images:
            files += sorted(glob.glob(os.path.join(x, '*.jpg'))) if os.path.isdir(x) else [x]
        dates = set()
        for fn in sorted(files, key=lambda f: int(os.path.basename(f).split('.')[0])):
            ts = int(os.path.basename(fn).split('.')[0])
            dates.add(store.addFrame(ts, parseFrame(fn)))
        print(json.dumps({'frames': len(files), 'dates': sorted(dates)}))
    elif a.cmd == 'parse':
        print(json.dumps(parseFrame(a.image), indent=1))


if __name__ == '__main__':
    main()
