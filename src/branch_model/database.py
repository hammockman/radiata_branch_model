"""Database storage layer for the pine tree simulation.

This module manages the SQLite schema initialization and batch insertions of
simulated branch states at each step.
"""

import sqlite3
from typing import List, Tuple
from .simulation import BranchState


def init_db(db_path: str) -> None:
    """Initializes the SQLite database and creates the branch_growth table.

    Clears any existing data to ensure a clean run.

    Args:
        db_path: Path to the SQLite database file.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Drop existing table if any to ensure clean simulation export
    cursor.execute("DROP TABLE IF EXISTS branch_growth")

    cursor.execute("""
        CREATE TABLE branch_growth (
            branch_id TEXT,
            time_step INTEGER,
            whorl_number INTEGER,
            stem_diameter REAL,
            branch_azimuth REAL,
            branch_age INTEGER,
            branch_height_in_stem REAL,
            branch_length REAL,
            branch_diameter_at_base REAL,
            branch_angle REAL,
            is_alive INTEGER,
            PRIMARY KEY (branch_id, time_step)
        )
    """)

    # Index for fast filtering by time_step or branch ID
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_timestep ON branch_growth (time_step)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_branch_id ON branch_growth (branch_id)"
    )

    conn.commit()
    conn.close()


def save_branch_states(db_path: str, states: List[BranchState]) -> None:
    """Persists a list of BranchState snapshots to the SQLite database.

    Args:
        db_path: Path to the SQLite database file.
        states: A list of BranchState instances to insert.
    """
    if not states:
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    insert_query = """
        INSERT INTO branch_growth (
            branch_id,
            time_step,
            whorl_number,
            stem_diameter,
            branch_azimuth,
            branch_age,
            branch_height_in_stem,
            branch_length,
            branch_diameter_at_base,
            branch_angle,
            is_alive
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    data_tuples: List[Tuple] = [
        (
            state.branch_id,
            state.time_step,
            state.whorl_number,
            state.stem_diameter,
            state.branch_azimuth,
            state.branch_age,
            state.branch_height_in_stem,
            state.branch_length,
            state.branch_diameter_at_base,
            state.branch_angle,
            1 if state.is_alive else 0,
        )
        for state in states
    ]

    cursor.executemany(insert_query, data_tuples)
    conn.commit()
    conn.close()


def query_all_states(db_path: str) -> List[Tuple]:
    """Helper to query all stored branch records from the SQLite database.

    Args:
        db_path: Path to the SQLite database file.

    Returns:
        A list of database record tuples.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            branch_id,
            time_step,
            whorl_number,
            stem_diameter,
            branch_azimuth,
            branch_age,
            branch_height_in_stem,
            branch_length,
            branch_diameter_at_base,
            branch_angle,
            is_alive
        FROM branch_growth
        ORDER BY time_step, whorl_number, branch_id
    """)
    records = cursor.fetchall()
    conn.close()
    return records
