import csv
import io
import json
import os
from datetime import datetime, timedelta
from unittest import mock
import gym_graph

SAMPLE = os.path.join(os.path.dirname(__file__), "sample_counts.json")


def test_constants_present():
    assert gym_graph.TASK_NAME == "GymGraphHourly"
    assert gym_graph.RUN_DAYS == 7
    assert gym_graph.CSV_COLUMNS[0] == "timestamp"


def test_pct_occupancy_normal():
    assert gym_graph.pct_occupancy(31, 65) == 47.7


def test_pct_occupancy_zero_capacity_is_none():
    assert gym_graph.pct_occupancy(5, 0) is None


def test_pct_occupancy_none_inputs_is_none():
    assert gym_graph.pct_occupancy(None, 65) is None
    assert gym_graph.pct_occupancy(5, None) is None


def test_pct_occupancy_empty_gym():
    assert gym_graph.pct_occupancy(0, 65) == 0.0


def test_parse_records_maps_fields():
    with open(SAMPLE, encoding="utf-8") as f:
        raw = json.load(f)
    rows = gym_graph.parse_records(raw, "2026-07-21T17:00:00")
    assert len(rows) == 2
    first = rows[0]
    assert first["timestamp"] == "2026-07-21T17:00:00"
    assert first["location"] == "Marino Center - 3rd Floor Weight Room"
    assert first["facility"] == "Marino Recreation Center"
    assert first["last_count"] == 31
    assert first["total_capacity"] == 65
    assert first["pct_occupancy"] == 47.7
    assert first["is_closed"] is False


def test_parse_records_zero_capacity_blank_pct():
    with open(SAMPLE, encoding="utf-8") as f:
        raw = json.load(f)
    rows = gym_graph.parse_records(raw, "2026-07-21T17:00:00")
    assert rows[1]["pct_occupancy"] is None
    assert rows[1]["is_closed"] is True


def test_parse_records_keys_match_columns():
    with open(SAMPLE, encoding="utf-8") as f:
        raw = json.load(f)
    rows = gym_graph.parse_records(raw, "2026-07-21T17:00:00")
    assert list(rows[0].keys()) == gym_graph.CSV_COLUMNS


def test_append_rows_writes_header_once(tmp_path):
    path = tmp_path / "data" / "counts.csv"
    row = {c: "" for c in gym_graph.CSV_COLUMNS}
    row["location"] = "A"
    gym_graph.append_rows(str(path), [row])
    gym_graph.append_rows(str(path), [row])
    with open(path, newline="", encoding="utf-8") as f:
        lines = list(csv.reader(f))
    assert lines[0] == gym_graph.CSV_COLUMNS      # one header
    assert len(lines) == 3                          # header + 2 data rows


def test_append_rows_creates_missing_dir(tmp_path):
    path = tmp_path / "nested" / "data" / "counts.csv"
    row = {c: "" for c in gym_graph.CSV_COLUMNS}
    gym_graph.append_rows(str(path), [row])
    assert path.exists()


def test_window_expired_true_after_run_days():
    earliest = datetime(2026, 7, 21, 12, 0, 0)
    now = earliest + timedelta(days=7, seconds=1)
    assert gym_graph.window_expired(earliest, now) is True


def test_window_expired_false_within_window():
    earliest = datetime(2026, 7, 21, 12, 0, 0)
    now = earliest + timedelta(days=6, hours=23)
    assert gym_graph.window_expired(earliest, now) is False


def test_window_expired_none_earliest_is_false():
    assert gym_graph.window_expired(None, datetime(2026, 7, 30)) is False


def test_earliest_timestamp_reads_first_data_row(tmp_path):
    path = tmp_path / "counts.csv"
    row = {c: "" for c in gym_graph.CSV_COLUMNS}
    row["timestamp"] = "2026-07-21T12:00:00"
    gym_graph.append_rows(str(path), [row])
    assert gym_graph.earliest_timestamp(str(path)) == datetime(2026, 7, 21, 12, 0, 0)


def test_earliest_timestamp_missing_file_is_none(tmp_path):
    assert gym_graph.earliest_timestamp(str(tmp_path / "nope.csv")) is None


def test_fetch_counts_parses_json():
    payload = b'[{"LocationName": "X", "LastCount": 1, "TotalCapacity": 2, "IsClosed": false, "FacilityName": "F"}]'
    fake = io.BytesIO(payload)
    with mock.patch("gym_graph.urlopen", return_value=fake) as m:
        data = gym_graph.fetch_counts("http://example.test")
    assert data[0]["LocationName"] == "X"
    # verify a Request with User-Agent was used
    req = m.call_args[0][0]
    assert req.get_header("User-agent") == gym_graph.USER_AGENT


def test_render_graph_produces_png(tmp_path):
    csv_path = tmp_path / "counts.csv"
    rows = []
    for hour, pct in [("2026-07-21T12:00:00", 40.0), ("2026-07-21T13:00:00", 55.0)]:
        r = {c: "" for c in gym_graph.CSV_COLUMNS}
        r.update(timestamp=hour, location="Gym A", pct_occupancy=pct)
        rows.append(r)
    gym_graph.append_rows(str(csv_path), rows)
    png_path = tmp_path / "occupancy.png"
    gym_graph.render_graph(str(csv_path), str(png_path))
    assert png_path.exists() and png_path.stat().st_size > 0


def test_main_stops_when_window_expired(tmp_path):
    csv_path = tmp_path / "counts.csv"
    row = {c: "" for c in gym_graph.CSV_COLUMNS}
    row["timestamp"] = "2026-07-01T12:00:00"   # >7 days before `now` below
    row["location"] = "Gym A"
    row["pct_occupancy"] = 30.0
    gym_graph.append_rows(str(csv_path), [row])

    with mock.patch("gym_graph.fetch_counts") as fetch, \
         mock.patch("gym_graph.delete_scheduled_task") as deltask:
        rc = gym_graph.main(str(csv_path), str(tmp_path / "g.png"),
                            now=datetime(2026, 7, 21, 12, 0, 0))
    assert rc == 0
    fetch.assert_not_called()          # did not collect
    deltask.assert_called_once()       # removed its own task


def test_main_collects_and_graphs(tmp_path):
    csv_path = tmp_path / "counts.csv"
    png_path = tmp_path / "g.png"
    payload = [{"LocationName": "Gym A", "FacilityName": "F", "TotalCapacity": 50,
                "LastCount": 25, "IsClosed": False}]
    with mock.patch("gym_graph.fetch_counts", return_value=payload), \
         mock.patch("gym_graph.delete_scheduled_task") as deltask:
        rc = gym_graph.main(str(csv_path), str(png_path),
                            now=datetime(2026, 7, 21, 12, 0, 0))
    assert rc == 0
    deltask.assert_not_called()
    assert png_path.exists()
    with open(csv_path, newline="", encoding="utf-8") as f:
        data = list(csv.DictReader(f))
    assert data[0]["location"] == "Gym A"
    assert data[0]["pct_occupancy"] == "50.0"


def test_main_returns_1_on_fetch_error(tmp_path):
    with mock.patch("gym_graph.fetch_counts", side_effect=OSError("boom")):
        rc = gym_graph.main(str(tmp_path / "c.csv"), str(tmp_path / "g.png"),
                            now=datetime(2026, 7, 21, 12, 0, 0))
    assert rc == 1
    assert not (tmp_path / "c.csv").exists()   # nothing written on failure


def test_delete_scheduled_task_invokes_schtasks():
    with mock.patch("gym_graph.subprocess.run") as run:
        gym_graph.delete_scheduled_task()
    run.assert_called_once()
    args, kwargs = run.call_args
    assert args[0] == ["schtasks", "/Delete", "/TN", "GymGraphHourly", "/F"]
    assert kwargs["check"] is False


def test_delete_scheduled_task_swallows_oserror():
    with mock.patch("gym_graph.subprocess.run", side_effect=OSError("boom")):
        gym_graph.delete_scheduled_task()   # must not raise
