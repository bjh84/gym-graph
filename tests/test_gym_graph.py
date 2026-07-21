import gym_graph


def test_constants_present():
    assert gym_graph.TASK_NAME == "GymGraphHourly"
    assert gym_graph.RUN_DAYS == 7
    assert gym_graph.CSV_COLUMNS[0] == "timestamp"
