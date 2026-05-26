#!/usr/bin/env python3
"""Wrapper CLI script to run the pine tree branch growth simulation.

Executes the model, persists the records to SQLite, renders a 3D plot,
supports generating growth animations, and displays interactive 3D views
at 5-year intervals.
"""

# ruff: noqa: E402

import argparse
import os
import sys

# Automatically locate the branch_model module within the src/ directory
src_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "src"))
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from branch_model.simulation import TreeSimulation
from branch_model.database import init_db, save_branch_states
from branch_model.visualization import (
    plot_tree_3d,
    animate_tree_growth,
    show_interactive_rendering,
)


def report_summary(sim: TreeSimulation, year: int) -> None:
    """Computes and prints intermediate/final simulation statistics to the console."""
    total_branches = len(sim.branches)
    living_branches = sum(1 for b in sim.branches if b.is_alive)
    base_diam_cm = sim.calculate_stem_diameter(0.0) * 100.0
    stem_14_cm = sim.calculate_stem_diameter(1.4) * 100.0

    if sim.branches:
        avg_branch_diam_cm = (
            sum(b.diameter for b in sim.branches) / len(sim.branches)
        ) * 100.0
        max_branch_diam = max(b.diameter for b in sim.branches)
        max_branch_diam_cm = max_branch_diam * 100.0
        largest_whorl_id = max(sim.branches, key=lambda b: b.diameter).whorl_number
    else:
        avg_branch_diam_cm = 0.0
        max_branch_diam_cm = 0.0
        largest_whorl_id = "N/A"

    print(f"\n📊 --- SIMULATION STATISTICS REPORT (YEAR {year}) ---")
    print(f"  Final Tree Height      : {sim.height:.2f} meters")
    print(f"  Stem Base Diameter     : {base_diam_cm:.2f} cm")
    print(f"  Stem Diameter at 1.4m   : {stem_14_cm:.2f} cm")
    print(f"  Total Whorls Formed    : {sim.total_whorls}")
    print(f"  Total Spawned Branches : {total_branches}")
    print(f"  Active Living Canopy   : {living_branches} branches")
    print(f"  Self-Shaded (Dead)     : {total_branches - living_branches} branches")
    print(f"  Avg Branch Diameter    : {avg_branch_diam_cm:.2f} cm")
    print(f"  Max Branch Diameter    : {max_branch_diam_cm:.2f} cm")
    print(f"  Whorl of Max Branch    : W{largest_whorl_id}")
    print("-" * 60)


def main() -> None:
    """Parses command-line arguments, runs simulation, and saves results."""
    parser = argparse.ArgumentParser(
        description="Simulate the growth of a pine tree (Pinus radiata) over time.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "-y",
        "--years",
        type=int,
        default=20,
        help="Number of growth years (time steps) to simulate. Must be between 1 and 50.",
    )
    parser.add_argument(
        "-d",
        "--db",
        type=str,
        default="tree_growth.db",
        help="Path to the output SQLite database file.",
    )
    parser.add_argument(
        "-o",
        "--output-img",
        type=str,
        default="doc/tree_3d.png",
        help="Path where the 3D visualization image should be saved.",
    )
    parser.add_argument(
        "-s",
        "--seed",
        type=int,
        default=None,
        help="Optional seed for the random number generator to ensure reproducibility.",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="Show an interactive 3D window at 5-year intervals (paused during simulation).",
    )
    parser.add_argument(
        "--interactive-interval",
        type=int,
        default=0,
        help="Interactive rendering window display interval in years (0 to disable, or at end).",
    )
    parser.add_argument(
        "--summary-interval",
        type=int,
        default=0,
        help="Print simulation statistics report interval in years (0 to disable, or at end).",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=str,
        default="config.toml",
        help="Path to the heavily commented TOML file containing model parameters.",
    )
    parser.add_argument(
        "-a",
        "--animate",
        action="store_true",
        help="Generate a 3D animated growth GIF and save it to doc/tree_growth.gif.",
    )

    args = parser.parse_args()

    # Input validation
    if args.years < 1 or args.years > 50:
        print(
            f"Error: Simulation years must be between 1 and 50 (provided: {args.years}).",
            file=sys.stderr,
        )
        sys.exit(1)

    # Determine dynamic intervals
    interactive_interval = args.interactive_interval
    if args.interactive and interactive_interval == 0:
        interactive_interval = 5

    summary_interval = args.summary_interval

    print("=" * 60)
    print("🌲 PINE TREE SIMULATION ENGINE (Pinus radiata Model)")
    print("=" * 60)
    print(f"  Simulation Span : {args.years} years")
    print(f"  SQLite Database : {args.db}")
    print(f"  3D Visualization: {args.output_img}")
    if interactive_interval > 0:
        print(
            f"  Interactive Mode: Enabled (every {interactive_interval} years and at end)"
        )
    if summary_interval > 0:
        print(
            f"  Summary Interval: Enabled (every {summary_interval} years and at end)"
        )
    if args.animate:
        print("  Animation Mode  : Enabled (doc/tree_growth.gif)")
    if args.seed is not None:
        print(f"  Random Seed     : {args.seed}")
    print("-" * 60)

    # Load configuration parameters from TOML file if available
    config_params = {}
    if os.path.exists(args.config):
        print(f"Loading model parameters from config file: {args.config}")
        try:
            import tomllib

            with open(args.config, "rb") as f:
                data = tomllib.load(f)
            # Flatten the nested TOML sections
            for section in ["stem", "whorl", "branch_growth", "mortality"]:
                if section in data:
                    config_params.update(data[section])
        except Exception as e:
            print(f"Warning: Failed to load config file: {e}. Using defaults.")
    else:
        if args.config != "config.toml":
            print(f"Warning: Config file '{args.config}' not found. Using defaults.")

    # 1. Instantiate the simulation engine with custom loaded config parameters
    sim = TreeSimulation(seed=args.seed, **config_params)

    # 2. Run simulation step-by-step to save intermediate state to DB
    print("Simulating growth...")
    init_db(args.db)

    # We save base snapshot as step 0 (just starting values)
    # Then run the main year-by-year loop
    for step in range(1, args.years + 1):
        step_states = sim.step()
        save_branch_states(args.db, step_states)

        # Show interactive rendering at intervals if requested
        if (
            interactive_interval > 0
            and step % interactive_interval == 0
            and step < args.years
        ):
            show_interactive_rendering(sim, step)

        # Print summary report at intervals if requested
        if summary_interval > 0 and step % summary_interval == 0 and step < args.years:
            report_summary(sim, step)

    # Create target directory for visualizer if it doesn't exist
    img_dir = os.path.dirname(args.output_img)
    if img_dir:
        os.makedirs(img_dir, exist_ok=True)

    # 3. Generate static 3D visualization
    print("Rendering static 3D tree visualization...")
    plot_tree_3d(sim, args.output_img)

    # 4. Generate 3D animation if requested
    if args.animate:
        print("Rendering 3D growth animation (GIF)...")
        gif_path = "doc/tree_growth.gif"
        animate_tree_growth(sim, gif_path)
        print(f"  Animation saved successfully to: {os.path.abspath(gif_path)}")

    # 5. Display final interactive model if requested
    if interactive_interval > 0:
        show_interactive_rendering(sim, args.years)

    # 6. Print final Summary Statistics
    report_summary(sim, args.years)

    print("=" * 60)
    print(f"Database saved to  : {os.path.abspath(args.db)}")
    print(f"Visualization saved: {os.path.abspath(args.output_img)}")
    print("=" * 60)


if __name__ == "__main__":
    main()
