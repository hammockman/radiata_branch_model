"""3D tree visualization module using Matplotlib.

This module provides functions to plot a simulated tree in three dimensions,
render a 3D animated growth movie (GIF), and display interactive rendering windows
at specified steps.
"""

import os
import matplotlib.pyplot as plt
import numpy as np
from typing import Optional, List
from .simulation import TreeSimulation, BranchState


def draw_tree_axes(
    ax,
    step: int,
    whorl_heights: List[float],
    step_states: List[BranchState],
    tree_height: float,
    pipe_d_top: float,
    pipe_eta: float,
    max_range: float,
) -> None:
    """Clears and renders the tree wireframe and branches onto a given 3D axes.

    Args:
        ax: Matplotlib 3D Axes3D object to draw on.
        step: The current year step of the rendering.
        whorl_heights: Full list of whorl heights up to current step.
        step_states: List of BranchState snapshots representing branch shapes at this step.
        tree_height: Overall tree height at this step (meters).
        pipe_d_top: Dynamic top stem diameter parameter.
        pipe_eta: Pipe Model Theory area coupling factor.
        max_range: Fixed horizontal size range for consistent frame bounds.
    """
    # Set background styling to look elegant
    ax.set_facecolor("#fafafa")

    # --- 1. Draw the Tapered Stem (Pipe Model Trunk) ---
    # Filter whorl heights that have formed up to this tree height
    whorl_heights_at_step = sorted(
        list(set([h for h in whorl_heights if h <= tree_height] + [tree_height]))
    )

    # We will draw circular cross-sections at each whorl height to represent trunk thickness
    num_circle_pts = 16
    theta_circle = np.linspace(0, 2 * np.pi, num_circle_pts)

    # Store circle coordinates to draw vertical wireframe boundaries
    circle_coords = []

    # Local helper to calculate tapered diameter using only active branches in current states
    def get_stem_diam(h: float) -> float:
        active_sum_sq = sum(
            state.branch_diameter_at_base**2
            for state in step_states
            if state.is_alive and state.branch_height_in_stem > h
        )
        return float(np.sqrt(pipe_d_top**2 + pipe_eta * active_sum_sq))

    for h in whorl_heights_at_step:
        d_stem = get_stem_diam(h)
        r_stem = d_stem / 2.0

        x_c = r_stem * np.cos(theta_circle)
        y_c = r_stem * np.sin(theta_circle)
        z_c = np.full_like(theta_circle, h)

        # Plot the horizontal cross-section circle
        ax.plot3D(x_c, y_c, z_c, color="#6e5042", alpha=0.6, linewidth=1.2)
        circle_coords.append((x_c, y_c, z_c))

    # Connect the circles vertically to form a 3D tapered wireframe mesh
    for idx in range(len(circle_coords) - 1):
        x_c1, y_c1, z_c1 = circle_coords[idx]
        x_c2, y_c2, z_c2 = circle_coords[idx + 1]

        # Connect vertical lines (every 45 degrees)
        for step_idx in range(0, num_circle_pts, 2):
            ax.plot3D(
                [x_c1[step_idx], x_c2[step_idx]],
                [y_c1[step_idx], y_c2[step_idx]],
                [z_c1[step_idx], z_c2[step_idx]],
                color="#6e5042",
                alpha=0.4,
                linewidth=0.8,
            )

    # --- 2. Draw the Branches ---
    for s in step_states:
        azimuth_rad = np.radians(s.branch_azimuth)
        angle_rad = np.radians(s.branch_angle)  # vertical inclination angle

        # Unit vector along the branch
        v_b = np.array(
            [
                np.sin(angle_rad) * np.cos(azimuth_rad),
                np.sin(angle_rad) * np.sin(azimuth_rad),
                np.cos(angle_rad),
            ]
        )

        # Construct orthonormal vectors perpendicular to v_b for circles
        if abs(v_b[2]) < 0.9:
            w_ref = np.array([0.0, 0.0, 1.0])
        else:
            w_ref = np.array([1.0, 0.0, 0.0])

        u1 = np.cross(v_b, w_ref)
        u1 /= np.linalg.norm(u1)
        u2 = np.cross(v_b, u1)

        # 2a. Draw transparent foliage green halo for living branches
        if s.is_alive:
            halo_x = [0.0, s.branch_length * v_b[0]]
            halo_y = [0.0, s.branch_length * v_b[1]]
            halo_z = [
                s.branch_height_in_stem,
                s.branch_height_in_stem + s.branch_length * v_b[2],
            ]
            ax.plot3D(
                halo_x,
                halo_y,
                halo_z,
                color="#81c784",
                alpha=0.15,
                linewidth=18,
                solid_capstyle="round",
            )

        # 2b. Draw branch as a tapered wireframe mesh (on the same scale and fashion as the stem)
        num_branch_segments = 4
        theta_b_circle = np.linspace(0, 2 * np.pi, 8)
        b_circle_coords = []

        if s.is_alive:
            color_branch = "#2e7d32"  # Forest green
            alpha_branch = 0.8
        else:
            color_branch = "#a1887f"  # Dead branch grey-brown
            alpha_branch = 0.4

        for j in range(num_branch_segments + 1):
            fraction = j / num_branch_segments
            dist = fraction * s.branch_length

            # Branch diameter tapers from simulated base to 1.5mm at the tip
            d_curr = s.branch_diameter_at_base * (1.0 - fraction) + 0.0015 * fraction
            r_curr = d_curr / 2.0

            # Center of this branch cross-section circle
            center = np.array([0.0, 0.0, s.branch_height_in_stem]) + dist * v_b

            # Circle coordinates perpendicular to branch direction vector
            x_bc = center[0] + r_curr * (
                np.cos(theta_b_circle) * u1[0] + np.sin(theta_b_circle) * u2[0]
            )
            y_bc = center[1] + r_curr * (
                np.cos(theta_b_circle) * u1[1] + np.sin(theta_b_circle) * u2[1]
            )
            z_bc = center[2] + r_curr * (
                np.cos(theta_b_circle) * u1[2] + np.sin(theta_b_circle) * u2[2]
            )

            ax.plot3D(
                x_bc, y_bc, z_bc, color=color_branch, alpha=alpha_branch, linewidth=0.8
            )
            b_circle_coords.append((x_bc, y_bc, z_bc))

        # Connect consecutive branch circles longitudinally
        for j in range(len(b_circle_coords) - 1):
            x_c1, y_c1, z_c1 = b_circle_coords[j]
            x_c2, y_c2, z_c2 = b_circle_coords[j + 1]

            # Connect points along the branch surface (every 90 degrees)
            for step_idx in range(0, 8, 2):
                ax.plot3D(
                    [x_c1[step_idx], x_c2[step_idx]],
                    [y_c1[step_idx], y_c2[step_idx]],
                    [z_c1[step_idx], z_c2[step_idx]],
                    color=color_branch,
                    alpha=alpha_branch * 0.6,
                    linewidth=0.5,
                )

    # --- 3. Format Plot Grid & Bounds ---
    ax.set_xlim(-max_range, max_range)
    ax.set_ylim(-max_range, max_range)
    ax.set_zlim(0, max(tree_height * 1.05, 2.0))

    ax.set_xlabel("X (m)", fontsize=10)
    ax.set_ylabel("Y (m)", fontsize=10)
    ax.set_zlabel("Height (m)", fontsize=10)

    # Clean styling for scientific and premium look
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.view_init(elev=20, azim=45)

    ax.set_title(
        f"3D Pine Tree Simulation Model (Year {step})\n"
        f"Height: {tree_height:.2f}m | Total Branches: {len(step_states)}",
        fontsize=12,
        fontweight="semibold",
        pad=15,
    )


def plot_tree_3d(
    sim: TreeSimulation, output_path: str, title: Optional[str] = None
) -> None:
    """Generates a static 3D plot of the simulated tree at its final step.

    Args:
        sim: The TreeSimulation instance.
        output_path: File system path to save the PNG image.
        title: Optional title.
    """
    step = sim.current_step
    states = sim.history.get(step, [])

    # Calculate lateral branch spread bounds
    max_radius = 0.5
    for s in states:
        ang_rad = np.radians(s.branch_angle)
        dx = s.branch_length * np.sin(ang_rad)
        dy = s.branch_length * np.sin(ang_rad)
        max_radius = max(max_radius, np.sqrt(dx**2 + dy**2))
    max_range = max(max_radius * 1.2, sim.height * 0.5)

    fig = plt.figure(figsize=(10, 12))
    ax = fig.add_subplot(111, projection="3d")

    draw_tree_axes(
        ax=ax,
        step=step,
        whorl_heights=sim.whorl_heights,
        step_states=states,
        tree_height=sim.height,
        pipe_d_top=sim.pipe_d_top,
        pipe_eta=sim.pipe_eta,
        max_range=max_range,
    )

    if title:
        ax.set_title(title, fontsize=14, fontweight="bold", pad=20)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()


def animate_tree_growth(sim: TreeSimulation, output_path: str) -> None:
    """Generates a 3D animated growth movie (GIF) of the pine tree over its history.

    Args:
        sim: The TreeSimulation instance with full history.
        output_path: File system path where the animated GIF will be saved.
    """
    from matplotlib.animation import FuncAnimation

    # 1. Determine fixed coordinate limits based on final tree size
    final_step = sim.current_step
    final_states = sim.history.get(final_step, [])

    max_radius = 0.5
    for s in final_states:
        ang_rad = np.radians(s.branch_angle)
        dx = s.branch_length * np.sin(ang_rad)
        dy = s.branch_length * np.sin(ang_rad)
        max_radius = max(max_radius, np.sqrt(dx**2 + dy**2))
    max_range = max(max_radius * 1.2, sim.height * 0.5)

    fig = plt.figure(figsize=(9, 10))
    ax = fig.add_subplot(111, projection="3d")

    # Update frame function
    def update(frame: int) -> None:
        ax.clear()
        step = frame + 1  # 1-indexed years
        step_states = sim.history.get(step, [])

        # Estimate heights at step
        max_branch_h = max((s.branch_height_in_stem for s in step_states), default=0.0)
        tree_height_at_step = max_branch_h + 1.2
        if step == final_step:
            tree_height_at_step = sim.height

        draw_tree_axes(
            ax=ax,
            step=step,
            whorl_heights=sim.whorl_heights,
            step_states=step_states,
            tree_height=tree_height_at_step,
            pipe_d_top=sim.pipe_d_top,
            pipe_eta=sim.pipe_eta,
            max_range=max_range,
        )

    frames = range(final_step)
    ani = FuncAnimation(fig, update, frames=frames, repeat=False)

    # Save to animated GIF
    ani.save(output_path, writer="pillow", fps=5)
    plt.close()


def show_interactive_rendering(sim: TreeSimulation, step: int) -> None:
    """Displays an interactive 3D window of the tree at the current step.

    Handles headless environments gracefully without throwing errors.

    Args:
        sim: The TreeSimulation instance.
        step: The year step to display.
    """
    if not os.environ.get("DISPLAY"):
        print(
            f"  [Notice] Display server not detected. Skipping interactive 3D window for Year {step}."
        )
        return

    states = sim.history.get(step, [])
    max_radius = 0.5
    for s in states:
        ang_rad = np.radians(s.branch_angle)
        dx = s.branch_length * np.sin(ang_rad)
        dy = s.branch_length * np.sin(ang_rad)
        max_radius = max(max_radius, np.sqrt(dx**2 + dy**2))

    max_branch_h = max((s.branch_height_in_stem for s in states), default=0.0)
    tree_height_at_step = max_branch_h + 1.2
    if step == sim.current_step:
        tree_height_at_step = sim.height

    max_range = max(max_radius * 1.2, tree_height_at_step * 0.5)

    print(
        f"  Showing interactive 3D rendering window for Year {step}... Close the window to resume."
    )

    try:
        import sys

        fig = plt.figure(figsize=(10, 12))
        ax = fig.add_subplot(111, projection="3d")

        draw_tree_axes(
            ax=ax,
            step=step,
            whorl_heights=sim.whorl_heights,
            step_states=states,
            tree_height=tree_height_at_step,
            pipe_d_top=sim.pipe_d_top,
            pipe_eta=sim.pipe_eta,
            max_range=max_range,
        )

        # In headless automated environments (e.g. non-interactive script or agent runs),
        # automatically close the window after 1.5 seconds to avoid blocking.
        if os.environ.get("ANTIGRAVITY_AGENT") or not sys.stdin.isatty():
            print(
                "  [Notice] Automated agent environment detected. Window will auto-close in 1.5 seconds."
            )
            timer = fig.canvas.new_timer(interval=1500)
            timer.add_callback(plt.close, fig)
            timer.start()

        plt.show()
    except Exception as e:
        print(f"  [Warning] Failed to render interactive window: {e}")
    finally:
        plt.close("all")
