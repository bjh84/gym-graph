# gym-graph — Design Spec

**Date:** 2026-07-21
**Status:** Approved

## Purpose

Collect Northeastern University rec-facility live occupancy once per hour for
about a week, and produce a graph of occupancy over time. Runs on a Windows
machine via Task Scheduler.

## Data source

The public page https://recreation.northeastern.edu/live-facility-counts/
embeds a Connect2Concepts widget that reads from a public JSON API:

```
GET https://goboardapi.azurewebsites.net/api/FacilityCount/GetCountsByAccount?AccountAPIKey=2a2be0d8-df10-4a48-bedd-b3bc0cd628e7
```

No authentication is required beyond the account key embedded in the widget URL.
One call returns an array with all tracked locations. Relevant fields per record:

| Field                    | Use                                              |
|--------------------------|--------------------------------------------------|
| `LocationName`           | Location label (e.g. "Marino Center - Gymnasium")|
| `FacilityName`           | Parent facility                                  |
| `TotalCapacity`          | Max capacity                                     |
| `LastCount`              | **Real current occupancy** (the meaningful count)|
| `LastUpdatedDateAndTime` | API's own last-update time                       |
| `IsClosed`               | Whether the location is currently closed         |

Note: the `CountOfParticipants` and `PercetageCapacity` fields are stale/zero in
observed responses; `LastCount` holds the real occupancy. Occupancy percentage is
computed by us as `LastCount / TotalCapacity * 100`.

The 8 tracked locations (as of 2026-07-21):

- SquashBusters - 4th Floor (cap 60)
- Marino Center - Studio A (cap 33)
- Marino Center - Studio B (cap 33)
- Marino Center - 2nd Floor (cap 105)
- Marino Center - Gymnasium (cap 60)
- Marino Center - 3rd Floor Weight Room (cap 65)
- Marino Center - 3rd Floor Select & Cardio (cap 90)
- Marino Center - 1st Floor Weight Room (cap 35)

The location list is not hard-coded; whatever the API returns is recorded.

## Architecture

A single script, `gym_graph.py`, performs three steps per run:

1. **Fetch** — `GET` the JSON endpoint using the stdlib `urllib.request`
   (no `requests` dependency), with a timeout (~15s) and a browser `User-Agent`.
2. **Store** — append one row per location to `data/counts.csv`.
3. **Graph** — read the full CSV and regenerate `data/occupancy.png`.

Fetch, store, and graph are separate functions so each can be tested in
isolation. One script means Task Scheduler triggers a single command and the
graph is always current.

## Data storage — `data/counts.csv`

One row per location per run. Header written once on file creation.

| Column           | Notes                                                        |
|------------------|--------------------------------------------------------------|
| `timestamp`      | When *we* fetched, local time, ISO 8601 (e.g. `2026-07-21T17:00:00`) |
| `location`       | `LocationName`                                               |
| `facility`       | `FacilityName`                                               |
| `last_count`     | `LastCount`                                                  |
| `total_capacity` | `TotalCapacity`                                              |
| `pct_occupancy`  | `last_count / total_capacity * 100`, blank if capacity is 0/missing |
| `is_closed`      | `IsClosed`                                                   |

`timestamp` uses our own fetch time so points are evenly spaced hourly even if
the API's `LastUpdatedDateAndTime` lags.

## Graph — `data/occupancy.png`

- X-axis: time. Y-axis: % occupancy (0–100).
- One line per location (all locations plotted), legend by location name.
- Title includes the latest fetch timestamp; gridlines for readability.
- Regenerated fresh from the entire CSV on every run.

## Auto-stop after one week

Collection stops automatically after ~7 days, via two independent mechanisms:

1. **Task Scheduler end date.** The `schtasks` registration includes an end date
   7 days out (`/ED`), so Windows stops triggering the task on its own.
2. **Script self-guard.** At the start of each run, the script reads the earliest
   `timestamp` in `data/counts.csv`. If that first data point is more than 7 days
   old, the script:
   - skips fetching/storing (no new data),
   - deletes its own scheduled task (`schtasks /Delete /TN <name> /F`),
   - logs "collection complete" and exits, leaving the existing CSV and PNG intact.

The run-duration (7 days) and the scheduled-task name are module-level constants
so both the self-guard and the README's `schtasks` command stay in sync. On the
very first run the CSV does not yet exist, so the self-guard is skipped and
collection proceeds normally.

## Error handling

- Network/HTTP failure or invalid JSON: log the error and exit without writing
  to the CSV (skip the hour rather than record garbage). The next scheduled run
  retries automatically.
- Closed locations (`IsClosed: true`): still recorded — the count is real data.
- Missing or zero `TotalCapacity`: `pct_occupancy` left blank; no crash.

## Scheduling

- `run_hourly.bat` wraps `py gym_graph.py` executed from the project directory.
- README documents a `schtasks` command to register an hourly Windows Task
  pointing at the batch file, including an end date 7 days out (`/ED`). The user
  runs this once; Windows handles the rest and stops after a week.

## Testing

- Unit-test the parse step (raw JSON → rows) and the percentage calculation
  against a saved sample JSON fixture (`tests/sample_counts.json`) — no network.
- Unit-test CSV append (header written once, rows appended correctly).
- Smoke-test graphing: runs without error on sample data and produces a PNG.
- Unit-test the self-guard "is collection window expired?" check (given an
  earliest timestamp, decide stop vs. continue) against fixed dates — no network,
  no actual task deletion.

## Project layout

```
gym-graph/
├── gym_graph.py          # fetch + store + graph
├── run_hourly.bat        # Task Scheduler entry point
├── requirements.txt      # matplotlib
├── tests/
│   ├── sample_counts.json
│   └── test_gym_graph.py
├── data/                 # counts.csv + occupancy.png (git-ignored)
└── README.md             # setup + schtasks command
```

## Non-goals (YAGNI)

- No data retention/rotation (one week of hourly data is tiny).
- No database (CSV is sufficient).
- No interactive/web graph (static PNG only).
- No alerting or historical backfill.
