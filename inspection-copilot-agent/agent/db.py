"""SQLite store of inspection results + a deterministic synthetic data seeder."""
from __future__ import annotations

import random
import sqlite3

DEFECT_TYPES = ["scratch", "dent", "crack", "discoloration"]
LOCATIONS = ["front", "back", "left edge", "right edge", "camera area", "screen corner"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    model TEXT NOT NULL,
    batch_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS defects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL REFERENCES devices(device_id),
    type TEXT NOT NULL,
    severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
    length_mm REAL NOT NULL,
    location TEXT NOT NULL
);
"""


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def seed(conn: sqlite3.Connection, n_devices: int = 30, seed_value: int = 42) -> None:
    """Synthetic data only. No real inspection data is included in this repository."""
    rng = random.Random(seed_value)
    models = ["Model-X1", "Model-X2", "Model-Z"]
    for i in range(1, n_devices + 1):
        device_id = f"DEV{i:03d}"
        conn.execute(
            "INSERT OR IGNORE INTO devices VALUES (?, ?, ?)",
            (device_id, rng.choice(models), f"B{(i - 1) // 10 + 1}"),
        )
        for _ in range(rng.choice([0, 0, 1, 2, 3, 5])):
            conn.execute(
                "INSERT INTO defects (device_id, type, severity, length_mm, location) VALUES (?,?,?,?,?)",
                (device_id, rng.choice(DEFECT_TYPES), rng.randint(1, 5),
                 round(rng.uniform(0.5, 25.0), 1), rng.choice(LOCATIONS)),
            )
    conn.commit()
