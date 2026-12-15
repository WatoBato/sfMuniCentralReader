# sfMuniCentralReader

Reads SFMTA's public MetroLO subway board (the "ATCS SMC Line Overview Display" at
[sfmunicentral.com](http://sfmunicentral.com/Enterprise/MetroLO.htm)) and turns it into
arrival and departure times for every Muni Metro train at every subway platform, to within about 3 seconds.

It saves what it sees, and writes stop events in the same CSV format that
[Headways](https://headways.transbay.dev) and transit-api use for `stop_events`.

Not affiliated with SFMTA. The board is a public page; please keep the reader polite (see below).

## Quick start

```sh
pip install git+https://github.com/WatoBato/sfMuniCentralReader
sfMuniCentralReader run
```

or with Docker:

```sh
docker build -t sfmunicentralreader .
docker run -d --name muniReader -v "$PWD/data:/data" sfmunicentralreader
```

That's it. Leave it running. Every 10 minutes (and when you stop it with Ctrl-C) it rewrites the day's files:

| File | What's in it |
|---|---|
| `data/frames/2026-12-15.jsonl` | one line per board frame (every 5 s): each train's track, position, platform, color, doors, car and line |
| `data/events/2026-12-15.jsonl` | one line per stop: car, line, platform, arrival and departure (board clock, epoch seconds) |
| `data/export/board-20261215.csv` | the same stops as CSV, before any GTFS join |
| `data/export/stopEvents-20261215.csv` | **Headways format**: stops joined to GTFS trips, ready to load |

Dates are Muni service days, which end at 3 AM Pacific. Frames take about 15 MB a day.
Add `--images` to also keep every raw JPEG (about 2 GB a day).

## Commands

```
sfMuniCentralReader [--data DIR] run      [--hours N] [--images] [--every SECONDS] [--no-match]
sfMuniCentralReader [--data DIR] build    [--date YYYY-MM-DD] [--no-match]   # rebuild exports from saved frames
sfMuniCentralReader [--data DIR] replay   IMAGES...                          # read saved <epoch>.jpg files into frames
sfMuniCentralReader parse IMAGE                                              # print the trains on one image
```

`--no-match` skips the GTFS join, so the reader makes no calls besides the board image.
`python -m sfMuniCentralReader` works too. `DATA_DIR` sets the data folder.

## How it reads the board

The page shows one 1860×800 JPEG that SFMTA redraws every 5 seconds. Its `Last-Modified` header is the
board clock to the second, so each frame gets that time.

1. Snap every pixel to the board's 16 colors.
2. Find train icons on the three track rows. The icon color says what the train is doing:
   **teal** = just stopped, **black box** = doors open (dwelling), **white** = moving.
   Dark red and magenta trains are at portals and turnbacks, not logged on to the train control system.
3. Read the vertical label next to each icon (`W2042` / `KK` = car 2042 on the K) by matching each
   character to a small set of trained shapes.
4. Follow each train from frame to frame, and cut its time at each platform into one visit.

### Truth rules

| | Rule | Exported as |
|---|---|---|
| Arrival | first teal frame at the platform (else the first black-box frame) | frame time − 2 s, error 3 s |
| Departure | last frame with the black box (doors still open) | frame time + 2 s, error 3 s |

The ±2 s puts each time in the middle of its 5 s frame. If the reader has no frame just before a visit
(it started mid-dwell, or the site was down), the arrival is left as 0 and `flags` gets bit 2.
A missing frame just after a visit leaves the departure as 0.

On a Dec 7 test evening, board arrivals matched transit-api's GPS arrivals within a median of 2 s.
Board departures came a median of 22 s before transit-api's, because doors close before the train leaves
the stop zone.

### Headways export

Columns: `service_date, agency, route, dir, trip_id, seq, stop_id, call, vehicle, block, run_key, arr, arr_err,
dep, dep_err, source, flags, sched_arr, sched_dep` (times in epoch seconds).

- `vehicle` is `SF:<car>` from the label.
- `trip_id`, `seq`, `call`, `route`, `dir`, `block` and scheduled times come from the public
  [transit-api](https://transitapi.transbay.dev): first by the car's trips that day
  (`/v2/history/vehicles/SF:<car>`), else by line and time at the stop (2-car trains sometimes show the other car's number).
- `source` is `board`. transit-api keeps whichever row has the lower error, so board rows (3 s) replace GPS guesses.
- Platform codes on the board (`POL`, `EMR`, …) map to GTFS stop ids in `sfMuniCentralReader/match.py`.
  Central Subway and surface platforms (`CT`, `US`, `YB`, `TT`, `MN`, `FP`, `BP`) are matched by name where the trip has them.

## Be polite to the site

- The reader asks at most **once every 5 seconds**, the same rate as the board page itself. You cannot set it faster.
  In December 2026 the site stopped answering for 16 minutes after someone polled it once a second.
- It asks just after each new frame should appear, so it rarely wastes a request.
- If a request fails it waits 10 s, then 20, 40, … up to 5 minutes, then tries again.
- Please run one reader, not many.

## Running it in the cloud

The board loads fine from cloud hosts (checked from a Google Cloud container in December 2026),
so no browser or home computer is needed. Any always-on host that can run Docker works. It needs very little:
one request every 5 s and well under 1 CPU and 200 MB of memory.

- **Railway**: new service from this repo (it finds the `Dockerfile`), add a volume mounted at `/data`.
- **Fly.io, a VPS, a Raspberry Pi**: `docker run` as above, with a volume or folder for `/data`.
- **A Mac**: `pip install` and run it under `launchd`, or in a terminal.

GitHub Actions and other short-lived job runners are a poor fit: the reader has to watch every frame,
and gaps leave holes in the data.

## Develop

```sh
pip install -e '.[test]'
pytest
```

`tests/fixtures/` holds real board frames from December 15, 2026, so the tests check the reader against the real board.

## Limits

- The label reader was trained on one evening of frames. If SFMTA changes the board's fonts, layout or
  colors, the platform positions in `board.py` and the shapes in `data/` need updating.
- The board shows no operator IDs.
- Times are as good as the 5 s frames: about ±3 s for arrivals and departures.
