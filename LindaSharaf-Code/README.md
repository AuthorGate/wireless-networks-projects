# Anchors as Live Calibrators

Simulation code for the paper **"Anchors as Live Calibrators: Label-Free Online Conformal Uncertainty for RSSI-Based Target Tracking in Wireless Sensor Networks"** (Linda Sharaf, An-Najah National University).

**Idea.** Every second, each anchor of the wireless sensor network is localized from the other anchors. Because its true position is known, this gives a real localization error measured in the current radio conditions. These errors size a conformal uncertainty circle around the tracked target, with no ground truth for the target. The same inter-anchor measurements detect faulty anchors.

**Main result (50 runs per cell, promised coverage 90%).** After walls appear or propagation drifts, the Kalman ellipse and a one-time survey calibration cover the target 4–11% of the time; this method keeps about 97%. A faulty anchor is detected within 4 s in every run, with no false alarms.

## Requirements
Python 3.10+, `numpy`, `scipy`, `matplotlib`:

    pip install numpy scipy matplotlib

## Run

    python run_all.py        # 8 setups x 50 seeds = 400 runs (~15 min on 2 cores) -> results.pkl
    python run_path2.py      # second trajectory, 4 scenarios x 50 seeds (~3-5 min) -> results_path2.pkl
    python make_results.py   # tables.md, tables.tex, fig_rolling.png, fig_timeseries_s2.png
    python stats.py          # 95% confidence intervals + paired Wilcoxon tests -> stats.md, stats_table.tex
    python hospital_eval.py hospital_rss.npz   # ray-traced hospital ward, 3 scenarios x 50 seeds (~15 min)
    python hospital_figs.py hospital_rss.npz   # fig_hospital.png (paper) + slide figures

    python demo.py           # 10-second live demo: anchor self-test, walls appear, anchor breaks (opens a plot)

All runs use fixed random seeds, so the numbers are reproducible. The saved results are included, so `make_results.py` works without re-running the experiments.

## Files
| File | Content |
|---|---|
| `sim.py` | The world: anchors, log-distance radio model with walls, drift and faults; least-squares localizer; Kalman filter |
| `method.py` | Leave-one-anchor-out self-test, normalized conformal radius, faulty-anchor detector (reciprocity test), all compared methods, scoring |
| `run_all.py` | Main experiment (scenarios S1–S4, anchor density 9/16/25) |
| `run_path2.py` | Robustness check on a second trajectory |
| `make_results.py` | Tables and figures of the paper |
| `tra2.npy`, `tra3.npy` | Trajectories from the baseline repository |
| `results.pkl`, `results_path2.pkl` | Saved results of all 600 runs |
| `tables.md`, `tables.tex` | Result tables |
| `demo.py` | Short live demonstration used in the discussion |
| `sionna_radio_map.py`, `sionna_radio_map.ipynb` | Radio map of one anchor drawn with NVIDIA Sionna RT (visualizes the wall/NLOS problem) |
| `sionna_radio_map.png` | The resulting Sionna RT radio map |
| `fix_repo.py`, `lesson2_kalman.py` | Tools for the baseline repository: compatibility fixes, and the corrected-Kalman coverage check (45.5%). Run them inside the baseline repository folder |

| `hospital_sionna.ipynb`, `hospital_sionna.py` | Builds the hospital ward (rooms, corridor, brick walls, doors, fire doors; ITU-R P.2040 materials at 2.4 GHz) and ray-traces all anchor signals with NVIDIA Sionna RT 2.2.1 (run in Google Colab, T4 GPU, ~10 min) |
| `hospital_rss.npz` | The ray-traced received powers (doors open / doors closed), produced by the notebook |
| `hospital_eval.py`, `hospital_figs.py` | Runs the method on the ray-traced ward; makes its figures |
| `hospital_results.md`, `hospital_tables.tex`, `fig_hospital.png`, `fig_hospital_rolling.png` | Hospital results and figures |
| `stats.py`, `stats.md` | Confidence intervals and significance tests |
| `slide_charts.py` | Presentation versions of the charts |

## Hospital ward case study (NVIDIA Sionna RT)
`hospital_sionna.ipynb` (Google Colab, Runtime -> Run all) builds a 50 m x 50 m ward and ray-traces line of sight, reflections and transmission through walls (up to 6 interactions, 10^6 rays per anchor) from each of the 16 ceiling anchors to every other anchor and to a 2 m grid of tag positions, for two versions: doors open, and doors + fire doors closed. A free-space self-test must print PASS. `hospital_eval.py` then replays the same trajectory on these powers (+4 dB fluctuation per reading, -100 dBm sensitivity) with the unchanged method and baselines.

## Sionna RT figure
`sionna_radio_map.ipynb` runs in Google Colab (Runtime -> Run all). It installs `sionna-rt`, places one anchor at 2.4 GHz in Sionna's built-in street scene, and saves `sionna_radio_map.png`: strong signal along the streets (line of sight), much weaker signal behind buildings. The paper's experiments use the log-distance model; Sionna is used here to visualize the problem.

## Extended (journal) version: extra experiments, analysis check, measured data

    python extra_experiments.py              # sensitivity (W, c, alpha, beacon period, fault size), adaptive Kalman
                                             # baseline, time series, detector trade-off, 20 tags at once
                                             # (~30 min on 2 cores) -> extra_results.pkl
    python theory_check.py                   # anchor-target mismatch delta+ and conditional coverage -> theory_check.pkl
    python real_data.py <utahcir> <rti> <umich>   # the three measured data sets -> real_results.pkl (~10 min)
    python extra_figs.py <utahcir>           # tables tab_*.tex and figures fig_conditional.png,
                                             # fig_real_office.png, fig_real_reciprocity.png

`method.py` now also contains the adaptive Kalman filter baseline (`AdaptiveKalman`, innovation-based
estimation of R) and options for the window, stabilizer, beacon period and fault size; with the default
options it reproduces the original 600 runs exactly.

**Measured data sets (not included; download them from their sources):**
| Folder argument | Data set | Where |
|---|---|---|
| `<utahcir>` | 44-node office network, channel impulse responses (folder containing `savedSig.mat`, `deviceLocs.mat`) | CRAWDAD utah/cir on IEEE DataPort (free IEEE account) |
| `<rti>` | 10-node basement network, 8 channels, person walking | `git clone https://github.com/npatwari/rti` |
| `<umich>` | 14-node Mica2 network, people entering/leaving a lab (folder containing `Y.mat`) | CRAWDAD umich/rss on IEEE DataPort |

| File | Content |
|---|---|
| `extra_experiments.py`, `extra_results.pkl` | Additional simulation experiments and their saved results |
| `theory_check.py`, `theory_check.pkl` | Checks of the analysis (Propositions 1-2) |
| `real_data.py`, `real_results.pkl` | Validation on the three measured data sets |
| `extra_figs.py`, `tab_*.tex`, `fig_conditional.png`, `fig_real_*.png` | Tables and figures of the extended paper |

## Credit and license
Built on [abdullahalsaidi16/wsn_localization_tracking](https://github.com/abdullahalsaidi16/wsn_localization_tracking) (GPL-3.0); this code is released under GPL-3.0 as well.
