import csv
import json
import os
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
    raw = json.load(open(SAMPLE, encoding="utf-8"))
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
    raw = json.load(open(SAMPLE, encoding="utf-8"))
    rows = gym_graph.parse_records(raw, "2026-07-21T17:00:00")
    assert rows[1]["pct_occupancy"] is None
    assert rows[1]["is_closed"] is True


def test_parse_records_keys_match_columns():
    raw = json.load(open(SAMPLE, encoding="utf-8"))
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
