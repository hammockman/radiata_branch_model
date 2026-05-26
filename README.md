# 🌲 Radiata Branch Growth Simulator

[![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Tests Status](https://img.shields.io/badge/tests-6%20passed-brightgreen.svg)](tests/)

A very simple, somewhat realistic, 3D growth simulator for *Pinus radiata*.

Useful in conjunction with a pruning simulator.

---

## 🎨 Visualizations

The simulation engine can produce images and animations:

| 3D Static Representation | 3D Animated Growth Movie |
|:---:|:---:|
| ![Static Tree Projection](doc/tree_3d.png) <br> *Final mature wireframe with volumetric needle canopy halos* | ![Animated Growth Gif](doc/tree_growth.gif) <br> *Year-by-year apical and secondary structural growth* |

---

## 🧠 Scientific & Biological Foundations

The simulator relies on dodgy interpretations of quasi-physiological principles:

### 1. Multinodal Whorl Formation
Unlike uninodal species that produce exactly one whorl of branches per year, young *Pinus radiata* trees are multinodal:
- **Youth:** Simulates Poisson-distributed multi-whorl formation (averaging ~2.7 whorls/year) with fewer branches per whorl (mean ~3.2).
- **Maturity:** Dampens whorl formation as the tree approaches maturity (approaching exactly 1.0 whorl/year) with higher branching density (mean ~7.5 branches/whorl), capped strictly between **1 and 7** branches.
- **Phyllotaxis:** Branch azimuths emerge following the Golden Angle ($137.5^\circ$) phyllotactic sequence with small stochastic variations. Branch angles are Gaussian-distributed around $60^\circ$ (normal limbs) and $90^\circ$ (horizontal limbs).

### 2. Internodal Spacing
Elongation between consecutive whorls is governed dynamically by a combination of current tree age ($t$) and height ($H$):
$$L_{\text{internode}} = L_{\text{average}} \times f_{\text{age}}(t) \times f_{\text{height}}(H) \times \text{Rayleigh}(R)$$
- Average spacing targets **0.55 meters**.
- As height approaches its Gompertz asymptote ($35$m), internode lengths dampen representing reduced vigor.
- Spacing is Rayleigh-scaled to simulate seasonal climate fluctuation.

### 3. Stem Taper (Pipe Model Theory)
Stem diameter at any height $h$ depends on the aggregate cross-sectional area of active (living) branches above that height:
$$D_{\text{stem}}(h, t) = \sqrt{D_{\text{top}}^2 + \eta \sum_{j \in \text{active above } h} d_{\text{branch}, j}(t)^2}$$
This is based on the hypothesis that stem diameter conserves the total cross-sectional area of water transport pathways (sapwood area) from the base to the terminal tip.

### 4. Shading & Branch Mortality
Branches experience self-shading as the canopy above them thickens. Shading is calculated based on the count of active whorls above a branch's height. Mortality is determined via a logistic self-shading curve:
$$P(\text{mortality}) = \frac{1}{1 + e^{-k_m (W_{\text{above}} - M_{\text{crit}})}}$$
Dead branches halt all elongation and secondary growth, and are visualised as bare gray wireframes.

---

## ⚙️ Model Parameterization (`config.toml`)

All growth parameters are fully customizable through a heavily commented TOML file:

```toml
[stem]
gompertz_a = 35.0      # Maximum physical tree height asymptote (meters)
gompertz_b = 3.5       # Gompertz early-phase displacement parameter
gompertz_k = 0.1       # Gompertz growth rate constant
pipe_eta = 1.8         # Pipe Model Theory cross-sectional area scaling factor
pipe_d_top = 0.01      # Minimum stem diameter at terminal tip (meters)

[whorl]
average_internode_length = 0.55  # Target average whorl spacing (meters)
min_branches_per_whorl = 1        # Minimum branch count cap
max_branches_per_whorl = 7        # Maximum branch count cap
whorl_lambda_base = 1.0           # Annual whorls base Poisson rate
whorl_lambda_mult = 2.0           # Annual whorls multiplier rate
whorl_lambda_decay = 0.15         # Annual whorls age exponential decay factor
internode_age_base = 1.2          # Internode age scaling vigor base
internode_age_slope = 0.008       # Internode age scaling vigor decay slope
internode_age_min = 0.6           # Internode age scaling vigor min cap
internode_age_max = 1.4           # Internode age scaling vigor max cap
internode_height_base = 1.0       # Internode height scaling vigor base
internode_height_slope = 0.4      # Internode height scaling vigor decay slope
internode_height_min = 0.4        # Internode height scaling vigor min cap
internode_height_max = 1.2        # Internode height scaling vigor max cap

[branch_growth]
initial_length = 0.1   # Starting branch length (meters)
initial_diameter = 0.005 # Starting branch base diameter (meters)
max_rate = 1.2         # Maximum branch elongation rate (meters/year)
alpha_age = 0.08       # Branch age growth decay factor
beta_shade = 0.12      # Branch shading growth decay factor
c_d = 0.005            # Secondary branch growth scaling factor

[mortality]
m_crit = 7.0           # Shading index where branch death probability is 50%
k_m = 0.8              # Slope steepness of logistic mortality curve
```

---

## 🚀 Getting Started

### 📦 Installation
1. Clone the repository:
   ```bash
   git clone https://github.com/your-username/branch_model.git
   cd branch_model
   ```
2. Setup environment and install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

### 💻 Running the Simulation
Execute the main entrypoint wrapper:

```bash
python3 run_simulation.py --years 20 --config config.toml --summary-interval 5 --interactive-interval 10 --animate
```

### 🔑 CLI Argument Options
* `-y`, `--years`: Number of years to simulate (between 1 and 50, default: `20`).
* `-d`, `--db`: Path to save the SQLite database (default: `tree_growth.db`).
* `-o`, `--output-img`: Save path for the static 3D visualization (default: `doc/tree_3d.png`).
* `-c`, `--config`: Path to the parameters TOML file (default: `config.toml`).
* `--summary-interval`: Prints step-by-step intermediate statistics reports every $N$ years and at simulation completion (0 to disable).
* `--interactive-interval`: Launches interactive 3D rendering windows every $N$ years and at completion (0 to disable).
* `-a`, `--animate`: Compiles and saves the 3D animated growth GIF (`doc/tree_growth.gif`).
* `-s`, `--seed`: Custom random seed for deterministic reproduction.

---

## 🗃️ SQLite Database Schema

The simulation records all time-series results to an SQLite database (`tree_growth.db`). It creates the `branch_growth` table with a composite primary key `(branch_id, time_step)` and indexed query fields for ultra-fast downstream analysis.

### `branch_growth` Table Schema
| Column | Type | Description |
|:---|:---|:---|
| `branch_id` | `TEXT` | Unique alphanumeric branch identifier (e.g. `W12_B3`) |
| `time_step` | `INTEGER` | Year step of the simulation |
| `whorl_number` | `INTEGER` | Whorl sequence index containing this branch |
| `stem_diameter` | `REAL` | Calculated stem diameter at this branch's attachment height (meters) |
| `branch_azimuth` | `REAL` | Branch horizontal direction angle (0 to 360 degrees) |
| `branch_age` | `INTEGER` | Current age of this individual branch (years) |
| `branch_height_in_stem` | `REAL` | Branch vertical attachment height along the trunk (meters) |
| `branch_length` | `REAL` | Current length of the branch (meters) |
| `branch_diameter_at_base`| `REAL` | Current base diameter of the branch (meters) |
| `branch_angle` | `REAL` | Branch vertical orientation angle (30 to 110 degrees) |
| `is_alive` | `INTEGER` | Binary survival status (1 = Alive, 0 = Shaded/Dead) |

---

## 🧪 Verification and Quality Control

Run the full pytest suite to verify biological, geometric, and database integrity constraints:

```bash
PYTHONPATH=src pytest tests/
```

### Verified Asserts
1. **Gompertz Growth Boundedness:** Validates height trajectory limits.
2. **Geometric Phyllotaxis:** Checks branch angles and Golden Angle azimuthal distributions.
3. **Pipe Model area Check:** Verifies area conservation laws.
4. **Frozen Mortality State:** Confirms dead branches remain completely static in size.
5. **Lossless DB Persistence:** Assures 100% precise database serialization and recovery.
6. **TOML Configuration Loading:** Validates parameters parsing and keyword unpacking.
