"""Unit tests for the pine tree stem and branch simulation engine.

This module validates the biological, physical, and geometric constraints of
the TreeSimulation class using pytest, fulfilling the role of the 'Auditor' persona.
"""

import os
import pytest
import numpy as np
from branch_model.simulation import TreeSimulation
from branch_model.database import init_db, save_branch_states, query_all_states


def test_gompertz_height_growth() -> None:
    """Verifies that height growth follows a non-decreasing, bounded curve."""
    # Ensure reproducibility with a fixed seed
    sim = TreeSimulation(seed=42)

    # Initial height should be positive and small
    assert sim.height > 0.0
    assert sim.height < 2.0

    last_height = sim.height
    for _ in range(5):
        sim.step()
        assert sim.height > last_height  # Non-decreasing height
        last_height = sim.height

    # Height should not exceed asymptote + some Rayleigh variation buffer
    assert sim.height < 45.0


def test_whorl_and_branch_formation() -> None:
    """Validates branch emerging geometric and phyllotactic properties."""
    sim = TreeSimulation(seed=123)

    # Run for 3 steps to form 3 whorls
    sim.run(3)

    assert len(sim.branches) > 0
    assert len(sim.whorl_heights) >= 4  # Initial (0) + at least 3 whorls formed

    # Check that each branch has valid geometry
    for b in sim.branches:
        assert 0.0 <= b.azimuth < 360.0
        assert 30.0 <= b.angle <= 110.0
        assert b.length >= 0.1
        assert b.diameter >= 0.005
        assert b.height in sim.whorl_heights


def test_pipe_model_theory_constraints() -> None:
    """Checks the Pipe Model Theory physical conservation law.

    The cross-sectional area of the stem at any height h must be greater than
    or equal to the sum of cross-sectional areas of all active branches above h.
    """
    sim = TreeSimulation(seed=777)
    sim.run(15)

    # Verify at multiple heights along the stem
    test_heights = [0.0, 2.0, 5.0, 10.0, sim.height - 2.0]
    for h in test_heights:
        if h >= sim.height:
            continue

        d_stem = sim.calculate_stem_diameter(h)
        area_stem = np.pi * (d_stem**2) / 4.0

        # Calculate cross-sectional area of active (living) branches above height h
        active_branches_above = [b for b in sim.branches if b.is_alive and b.height > h]
        sum_area_branches = sum(
            (np.pi * (b.diameter**2) / 4.0) for b in active_branches_above
        )

        # Pipe Model conservation assertion:
        # Since stem diameter formula is: D_stem^2 = D_top^2 + eta * sum(d_branch^2)
        # where eta >= 1.0, the stem cross section MUST be >= the sum of branch cross sections.
        assert area_stem >= sum_area_branches, (
            f"Physical violation at height {h}m: Stem Area ({area_stem:.6f}) < "
            f"Sum of Branch Areas ({sum_area_branches:.6f})"
        )


def test_branch_growth_and_mortality() -> None:
    """Validates that dead branches do not grow and mortality functions execute."""
    sim = TreeSimulation(seed=101)

    # Run for 20 years to ensure some self-shading occurs and branches die
    sim.run(25)

    # Ensure some branches have died due to self-shading
    dead_branches = [b for b in sim.branches if not b.is_alive]
    assert len(dead_branches) > 0, "No branches died in a 25-year simulation run."

    # Check that dead branches do not grow further
    for db in dead_branches:
        # Save current dimensions
        len_before = db.length
        diam_before = db.diameter

        # Run growth step on dead branch
        db.grow(current_step=sim.current_step + 1, whorls_above=15)

        # Assert dimensions remain frozen
        assert db.length == len_before
        assert db.diameter == diam_before


def test_database_persistence(tmp_path) -> None:
    """Ensures database serialization and recovery is lossless and exact."""
    db_file = os.path.join(tmp_path, "test_tree.db")

    sim = TreeSimulation(seed=888)
    sim.step()  # Step 1
    step_states = sim.step()  # Step 2

    # Save to SQLite
    init_db(db_file)
    save_branch_states(db_file, step_states)

    # Read back from SQLite
    records = query_all_states(db_file)

    assert len(records) == len(step_states)

    # Map records by branch ID for validation
    record_map = {rec[0]: rec for rec in records}

    for state in step_states:
        rec = record_map[state.branch_id]
        # Compare columns
        assert rec[0] == state.branch_id
        assert rec[1] == state.time_step
        assert rec[2] == state.whorl_number
        assert pytest.approx(rec[3]) == state.stem_diameter
        assert pytest.approx(rec[4]) == state.branch_azimuth
        assert rec[5] == state.branch_age
        assert pytest.approx(rec[6]) == state.branch_height_in_stem
        assert pytest.approx(rec[7]) == state.branch_length
        assert pytest.approx(rec[8]) == state.branch_diameter_at_base
        assert pytest.approx(rec[9]) == state.branch_angle
        assert rec[10] == (1 if state.is_alive else 0)


def test_toml_configuration(tmp_path) -> None:
    """Verifies that model parameters can be parsed from TOML and used in TreeSimulation."""
    toml_content = """
[stem]
gompertz_a = 40.0
gompertz_b = 2.5
gompertz_k = 0.05
pipe_eta = 2.1
pipe_d_top = 0.02

[whorl]
average_internode_length = 0.65
branch_lambda_base = 4.0
branch_lambda_slope = 0.15
min_branches_per_whorl = 2
max_branches_per_whorl = 6
whorl_lambda_base = 1.2
whorl_lambda_mult = 2.2
whorl_lambda_decay = 0.18
internode_age_base = 1.3
internode_age_slope = 0.009
internode_age_min = 0.5
internode_age_max = 1.5
internode_height_base = 1.1
internode_height_slope = 0.5
internode_height_min = 0.3
internode_height_max = 1.3

[branch_growth]
initial_length = 0.2
initial_diameter = 0.008
max_rate = 1.5
alpha_age = 0.05
beta_shade = 0.1
c_d = 0.006

[mortality]
m_crit = 5.0
k_m = 0.9
"""
    config_file = os.path.join(tmp_path, "config.toml")
    with open(config_file, "w") as f:
        f.write(toml_content)

    import tomllib

    with open(config_file, "rb") as f:
        data = tomllib.load(f)

    config_params = {}
    for section in ["stem", "whorl", "branch_growth", "mortality"]:
        if section in data:
            config_params.update(data[section])

    sim = TreeSimulation(seed=999, **config_params)
    assert sim.gompertz_a == 40.0
    assert sim.gompertz_b == 2.5
    assert sim.gompertz_k == 0.05
    assert sim.pipe_eta == 2.1
    assert sim.pipe_d_top == 0.02
    assert sim.average_internode_length == 0.65
    assert sim.branch_lambda_base == 4.0
    assert sim.branch_lambda_slope == 0.15
    assert sim.min_branches_per_whorl == 2
    assert sim.max_branches_per_whorl == 6
    assert sim.whorl_lambda_base == 1.2
    assert sim.whorl_lambda_mult == 2.2
    assert sim.whorl_lambda_decay == 0.18
    assert sim.internode_age_base == 1.3
    assert sim.internode_age_slope == 0.009
    assert sim.internode_age_min == 0.5
    assert sim.internode_age_max == 1.5
    assert sim.internode_height_base == 1.1
    assert sim.internode_height_slope == 0.5
    assert sim.internode_height_min == 0.3
    assert sim.internode_height_max == 1.3
    assert sim.initial_length == 0.2
    assert sim.initial_diameter == 0.008
    assert sim.max_rate == 1.5
    assert sim.alpha_age == 0.05
    assert sim.beta_shade == 0.1
    assert sim.c_d == 0.006
    assert sim.m_crit == 5.0
    assert sim.k_m == 0.9
