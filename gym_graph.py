"""Fetch Northeastern rec-facility live counts, store to CSV, graph to PNG."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from urllib.request import Request, urlopen

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

API_URL = (
    "https://goboardapi.azurewebsites.net/api/FacilityCount/"
    "GetCountsByAccount?AccountAPIKey=2a2be0d8-df10-4a48-bedd-b3bc0cd628e7"
)
TASK_NAME = "GymGraphHourly"
RUN_DAYS = 7
USER_AGENT = "Mozilla/5.0 (gym-graph data collector)"
HTTP_TIMEOUT = 15

CSV_COLUMNS = [
    "timestamp",
    "location",
    "facility",
    "last_count",
    "total_capacity",
    "pct_occupancy",
    "is_closed",
]


def fetch_counts(url=API_URL):
    """GET the counts API and return decoded JSON (list of records)."""
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def pct_occupancy(last_count, total_capacity):
    """Percent occupancy rounded to 1 decimal, or None if capacity unusable."""
    if last_count is None or not total_capacity:
        return None
    return round(last_count / total_capacity * 100, 1)


def parse_records(raw, timestamp):
    """Map API JSON records to CSV row dicts keyed by CSV_COLUMNS."""
    rows = []
    for rec in raw:
        last_count = rec.get("LastCount")
        total_capacity = rec.get("TotalCapacity")
        rows.append({
            "timestamp": timestamp,
            "location": rec.get("LocationName"),
            "facility": rec.get("FacilityName"),
            "last_count": last_count,
            "total_capacity": total_capacity,
            "pct_occupancy": pct_occupancy(last_count, total_capacity),
            "is_closed": rec.get("IsClosed"),
        })
    return rows


def append_rows(csv_path, rows):
    """Append row dicts to CSV, writing a header if the file is new."""
    os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
    file_exists = os.path.exists(csv_path)
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if not file_exists:
            writer.writeheader()
        writer.writerows(rows)


def earliest_timestamp(csv_path):
    """Return the datetime of the first data row, or None if unavailable."""
    if not os.path.exists(csv_path):
        return None
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            return datetime.fromisoformat(row["timestamp"])
    return None


def window_expired(earliest, now, run_days=RUN_DAYS):
    """True if the collection window (run_days) has elapsed since earliest."""
    if earliest is None:
        return False
    return now - earliest > timedelta(days=run_days)


def render_graph(csv_path, png_path):
    """Regenerate the occupancy-over-time PNG from the full CSV."""
    series = defaultdict(list)  # location -> list[(datetime, pct)]
    latest = None
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pct = row.get("pct_occupancy")
            if not pct:
                continue
            ts = datetime.fromisoformat(row["timestamp"])
            series[row["location"]].append((ts, float(pct)))
            latest = ts if latest is None or ts > latest else latest

    fig, ax = plt.subplots(figsize=(12, 7))
    for location in sorted(series):
        points = sorted(series[location])
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        ax.plot(xs, ys, marker="o", markersize=3, label=location)

    ax.set_xlabel("Time")
    ax.set_ylabel("Occupancy (%)")
    ax.set_ylim(0, 100)
    title = "Northeastern Rec Facility Occupancy"
    if latest is not None:
        title += f" (updated {latest.isoformat(timespec='minutes')})"
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize="small", loc="upper left")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(png_path, dpi=120)
    plt.close(fig)


def delete_scheduled_task(task_name=TASK_NAME):
    """Remove our own Windows scheduled task; ignore if it does not exist."""
    try:
        subprocess.run(
            ["schtasks", "/Delete", "/TN", task_name, "/F"],
            capture_output=True, check=False,
        )
    except OSError:
        pass  # not on Windows / schtasks unavailable


def main(csv_path="data/counts.csv", png_path="data/occupancy.png", now=None):
    """One collection cycle. Returns 0 on success/stop, 1 on error."""
    if now is None:
        now = datetime.now()

    if window_expired(earliest_timestamp(csv_path), now):
        print("Collection window complete; removing scheduled task.")
        delete_scheduled_task()
        return 0

    try:
        raw = fetch_counts()
        rows = parse_records(raw, now.isoformat(timespec="seconds"))
    except Exception as exc:  # network/HTTP/JSON — skip this hour
        print(f"Fetch failed, skipping this run: {exc}", file=sys.stderr)
        return 1

    append_rows(csv_path, rows)
    render_graph(csv_path, png_path)
    print(f"Recorded {len(rows)} locations at {now.isoformat(timespec='seconds')}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
