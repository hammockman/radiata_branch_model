"""Pine tree stem and branch growth simulation module.

This module implements the core physical and biological simulation logic for a
growing pine tree (based on Pinus radiata) over a given number of years.
"""

from dataclasses import dataclass
from typing import List, Dict, Optional
import numpy as np


@dataclass
class BranchState:
    """Represents the physical state of a branch at a specific time step.

    Attributes:
        branch_id: Unique identifier for the branch.
        time_step: The simulation year index.
        whorl_number: The index of the whorl from which this branch emerged.
        stem_diameter: The diameter of the stem at the branch attachment height (meters).
        branch_azimuth: The horizontal angle of the branch (degrees, 0-360).
        branch_age: The age of the branch (years).
        branch_height_in_stem: The attachment height of the branch on the stem (meters).
        branch_length: The length of the branch (meters).
        branch_diameter_at_base: The base diameter of the branch (meters).
        branch_angle: The vertical angle of the branch from the stem (degrees, 0-180).
        is_alive: True if the branch is currently living, False if dead.
    """

    branch_id: str
    time_step: int
    whorl_number: int
    stem_diameter: float
    branch_azimuth: float
    branch_age: int
    branch_height_in_stem: float
    branch_length: float
    branch_diameter_at_base: float
    branch_angle: float
    is_alive: bool


class Branch:
    """Represents a single branch in the tree simulation."""

    def __init__(
        self,
        branch_id: str,
        whorl_number: int,
        height: float,
        azimuth: float,
        angle: float,
        birth_step: int,
        initial_length: float = 0.1,
        initial_diameter: float = 0.005,
    ) -> None:
        """Initializes a new Branch instance.

        Args:
            branch_id: Unique identifier.
            whorl_number: Index of the whorl it belongs to.
            height: Attachment height on the stem (meters).
            azimuth: Horizontal angle (degrees, 0-360).
            angle: Vertical angle from the stem (degrees).
            birth_step: The time step (year) in which this branch was formed.
            initial_length: Starting length of the branch in meters.
            initial_diameter: Starting base diameter of the branch in meters.
        """
        self.branch_id: str = branch_id
        self.whorl_number: int = whorl_number
        self.height: float = height
        self.azimuth: float = azimuth
        self.angle: float = angle
        self.birth_step: int = birth_step
        self.length: float = initial_length
        self.diameter: float = initial_diameter
        self.is_alive: bool = True

    def get_age(self, current_step: int) -> int:
        """Calculates the branch age at the current time step.

        Args:
            current_step: The current year of the simulation.

        Returns:
            The branch age in years.
        """
        return current_step - self.birth_step

    def grow(
        self,
        current_step: int,
        whorls_above: int,
        max_rate: float = 1.2,
        alpha_age: float = 0.08,
        beta_shade: float = 0.12,
        c_d: float = 0.005,
    ) -> None:
        """Simulates branch secondary and elongation growth for one year.

        Elongation rate declines with branch age and shading (whorls above).
        Diameter increment is proportional to the branch's new length.

        Args:
            current_step: The current year of the simulation.
            whorls_above: Number of stem whorls located above this branch.
            max_rate: Base maximum elongation rate (meters/year).
            alpha_age: Age-related growth decline parameter.
            beta_shade: Shading-related growth decline parameter.
            c_d: Constant relating diameter increment to branch length.
        """
        if not self.is_alive:
            return

        age = self.get_age(current_step)
        # Elongation growth
        elongation = (
            max_rate * np.exp(-alpha_age * age) * np.exp(-beta_shade * whorls_above)
        )
        self.length += elongation

        # Secondary (diameter) growth - proportional to new branch length
        diameter_inc = c_d * self.length
        self.diameter += diameter_inc

    def evaluate_mortality(
        self, whorls_above: int, m_crit: float = 7.0, k_m: float = 0.8
    ) -> None:
        """Determines if the branch dies due to shading from whorls above.

        Uses a logistic mortality probability curve.

        Args:
            whorls_above: Number of stem whorls located above this branch.
            m_crit: Shading index where probability of death is 50%.
            k_m: Slope steepness parameter of the logistic mortality curve.
        """
        if not self.is_alive:
            return

        # Logistic probability of mortality
        p_death = 1.0 / (1.0 + np.exp(-k_m * (whorls_above - m_crit)))

        if np.random.rand() < p_death:
            self.is_alive = False


class TreeSimulation:
    """Manages the full pine tree stem and branch simulation engine."""

    DEFAULT_PARAMETERS = {
        "gompertz_a": 35.0,
        "gompertz_b": 3.5,
        "gompertz_k": 0.1,
        "pipe_eta": 1.8,
        "pipe_d_top": 0.01,
        "average_internode_length": 0.55,
        "branch_lambda_base": 3.0,
        "branch_lambda_slope": 0.12,
        "min_branches_per_whorl": 1,
        "max_branches_per_whorl": 7,
        "whorl_lambda_base": 1.0,
        "whorl_lambda_mult": 2.0,
        "whorl_lambda_decay": 0.15,
        "internode_age_base": 1.2,
        "internode_age_slope": 0.008,
        "internode_age_min": 0.6,
        "internode_age_max": 1.4,
        "internode_height_base": 1.0,
        "internode_height_slope": 0.4,
        "internode_height_min": 0.4,
        "internode_height_max": 1.2,
        "initial_length": 0.1,
        "initial_diameter": 0.005,
        "max_rate": 1.2,
        "alpha_age": 0.08,
        "beta_shade": 0.12,
        "c_d": 0.005,
        "m_crit": 7.0,
        "k_m": 0.8,
    }

    def __init__(self, seed: Optional[int] = None, **kwargs) -> None:
        """Initializes the TreeSimulation.

        Args:
            seed: Optional random seed for reproducibility.
            **kwargs: Configurable growth parameters overriding the defaults.
        """
        # Load defaults and override with provided kwargs
        params = self.DEFAULT_PARAMETERS.copy()
        params.update(kwargs)

        # Set parameters as attributes dynamically
        for key, val in params.items():
            setattr(self, key, val)

        if seed is not None:
            np.random.seed(seed)

        # Tree initial state
        self.height: float = self._gompertz_height(0)
        self.branches: List[Branch] = []
        self.whorl_heights: List[float] = [0.0]  # Whorl 0 is at base
        self.current_step: int = 0
        self.total_whorls: int = 0  # Running counter of whorls formed
        self.history: Dict[int, List[BranchState]] = {}

    def _gompertz_height(self, t: int) -> float:
        """Calculates expected cumulative height from a Gompertz curve at year t.

        Args:
            t: Tree age in years.

        Returns:
            The expected total height in meters.
        """
        return self.gompertz_a * np.exp(-self.gompertz_b * np.exp(-self.gompertz_k * t))

    def calculate_stem_diameter(self, height: float) -> float:
        """Computes the stem diameter at a given height using Pipe Model Theory.

        The stem cross-sectional area is proportional to the sum of the base
        cross-sectional areas of all living branches above that height.

        Args:
            height: Height along the stem (meters).

        Returns:
            Stem diameter at the specified height in meters.
        """
        # Sum of squared diameters of all active (living) branches above this height
        active_branch_sum_sq = sum(
            b.diameter**2 for b in self.branches if b.is_alive and b.height > height
        )
        # Pipe model formula: D_stem^2 = D_top^2 + eta * sum(d_branch^2)
        stem_diam_sq = (self.pipe_d_top**2) + (self.pipe_eta * active_branch_sum_sq)
        return float(np.sqrt(stem_diam_sq))

    def step(self) -> List[BranchState]:
        """Advances the simulation by one year.

        Performs:
            1. Apical height growth scaled by Rayleigh distribution.
            2. Creation of a new whorl of branches at the previous step's tip.
            3. Elongation, secondary growth, and mortality checks for existing branches.
            4. Taper/diameter calculation and snapshot logging.

        Returns:
            A list of BranchState snapshots for the current step.
        """
        self.current_step += 1
        t = self.current_step

        # 1. Determine number of whorls to form in this year based on tree age
        # Young trees produce multiple whorls; older trees produce fewer (uninodal)
        lambda_whorls = self.whorl_lambda_base + self.whorl_lambda_mult * np.exp(
            -self.whorl_lambda_decay * t
        )
        num_whorls = int(np.random.poisson(lam=lambda_whorls))
        num_whorls = max(1, min(4, num_whorls))

        # 2. Form whorls and spawn new branches
        for _ in range(num_whorls):
            self.total_whorls += 1
            whorl_idx = self.total_whorls
            whorl_height = self.height

            # Internodal lengths are governed by tree age and height, averaging ~self.average_internode_length
            f_age = np.clip(
                self.internode_age_base - self.internode_age_slope * t,
                self.internode_age_min,
                self.internode_age_max,
            )
            f_height = np.clip(
                self.internode_height_base
                - self.internode_height_slope * (self.height / self.gompertz_a),
                self.internode_height_min,
                self.internode_height_max,
            )
            L_expected = self.average_internode_length * f_age * f_height

            # Rayleigh scaling for internode variation
            rayleigh_scale = np.sqrt(2.0 / np.pi)
            r_multiplier = np.random.rayleigh(scale=rayleigh_scale)
            internode_len = max(0.1, L_expected * r_multiplier)

            # Grow stem tip height and record new whorl height
            self.height += internode_len
            self.whorl_heights.append(whorl_height)

            # Number of branches per whorl: young trees have fewer, older trees have more
            lambda_branches = self.branch_lambda_base + self.branch_lambda_slope * t
            num_branches = int(np.random.poisson(lam=lambda_branches))
            num_branches = max(
                self.min_branches_per_whorl,
                min(self.max_branches_per_whorl, num_branches),
            )

            # Golden angle phyllotaxis whorl base azimuth
            whorl_base_azimuth = (whorl_idx * 137.5) % 360.0

            for i in range(num_branches):
                branch_id = f"W{whorl_idx}_B{i}"
                # Spacing along the whorl circle with small normal noise
                azimuth = (
                    whorl_base_azimuth
                    + (i * 360.0 / num_branches)
                    + np.random.normal(0.0, 5.0)
                ) % 360.0

                # Branch angle using GMM
                if np.random.rand() < 0.8:
                    angle = np.random.normal(60.0, 8.0)
                else:
                    angle = np.random.normal(90.0, 8.0)
                angle = float(np.clip(angle, 30.0, 110.0))

                new_branch = Branch(
                    branch_id=branch_id,
                    whorl_number=whorl_idx,
                    height=whorl_height,
                    azimuth=float(azimuth),
                    angle=angle,
                    birth_step=t,
                    initial_length=self.initial_length,
                    initial_diameter=self.initial_diameter,
                )
                self.branches.append(new_branch)

        # 3. Growth and Mortality of existing branches
        for b in self.branches:
            if b.birth_step == t:
                # Newly born branches do not grow or die in their birth step
                continue

            # Calculate self-shading: number of whorls above this branch's attachment height
            whorls_above = sum(1 for h in self.whorl_heights if h > b.height)

            # Grow the branch
            b.grow(
                current_step=t,
                whorls_above=whorls_above,
                max_rate=self.max_rate,
                alpha_age=self.alpha_age,
                beta_shade=self.beta_shade,
                c_d=self.c_d,
            )

            # Evaluate mortality
            b.evaluate_mortality(
                whorls_above=whorls_above,
                m_crit=self.m_crit,
                k_m=self.k_m,
            )

        # 4. Snapshot logging and stem diameter calculations
        step_snapshots: List[BranchState] = []
        for b in self.branches:
            # Dynamic stem diameter at this branch's height
            stem_d = self.calculate_stem_diameter(b.height)

            snapshot = BranchState(
                branch_id=b.branch_id,
                time_step=t,
                whorl_number=b.whorl_number,
                stem_diameter=stem_d,
                branch_azimuth=b.azimuth,
                branch_age=b.get_age(t),
                branch_height_in_stem=b.height,
                branch_length=b.length,
                branch_diameter_at_base=b.diameter,
                branch_angle=b.angle,
                is_alive=b.is_alive,
            )
            step_snapshots.append(snapshot)

        self.history[t] = step_snapshots
        return step_snapshots

    def run(self, years: int) -> Dict[int, List[BranchState]]:
        """Simulates tree growth over a span of years.

        Args:
            years: Number of years to simulate (1 to 50).

        Returns:
            A dictionary mapping each time step (year) to a list of BranchState snapshots.
        """
        years = max(1, min(years, 50))  # Cap as requested
        for _ in range(years):
            self.step()
        return self.history
