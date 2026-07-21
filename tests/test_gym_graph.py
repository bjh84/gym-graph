import gym_graph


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
