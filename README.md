# gym-graph

Collects Northeastern rec-facility live occupancy once per hour for ~1 week and
regenerates a PNG graph of occupancy over time.

## Setup

```powershell
cd gym-graph
py -m pip install -r requirements.txt
```

## Run once (manual test)

```powershell
py gym_graph.py
```

Writes `data/counts.csv` and `data/occupancy.png`.

## Schedule hourly (Windows Task Scheduler)

Registers a task that runs every hour and automatically stops after 7 days
(`/ED` end date). Run once from the `gym-graph` folder. Replace the end date
with 7 days from today (format `MM/DD/YYYY`):

```powershell
$bat = Join-Path $PWD "run_hourly.bat"
schtasks /Create /TN "GymGraphHourly" /TR "`"$bat`"" /SC HOURLY /ED 07/28/2026 /F
```

The script also self-stops: on any run where the oldest data point is more than
7 days old, it skips collection and deletes the `GymGraphHourly` task.

## Stop early

```powershell
schtasks /Delete /TN "GymGraphHourly" /F
```

## Run tests

```powershell
py -m pytest -v
```
