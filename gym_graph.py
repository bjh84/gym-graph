"""Fetch Northeastern rec-facility live counts, store to CSV, graph to PNG."""
from __future__ import annotations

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
