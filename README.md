# EEE 4525 Control System Design — Two-Wheeled Self-Balancing Robot

End-to-end modeling, state-space controller & observer design (MATLAB), and real-time high-fidelity 3D physics verification (MuJoCo) for a Two-Wheeled Self-Balancing Robot.

## Repository Structure
- `matlab/controller_design_template.m` — Linearization, open-loop stability, controllability/observability, Pole Placement + Integral Action, Full-Order Luenberger Observer, Lyapunov stability check, and LQR design.
- `simulator/self_balancing_robot.xml` — 3D MuJoCo MJCF model with realistic rigid-body inertia, wheel-ground friction, torque actuators, wheel encoders, and IMU sensors.
- `simulator/controller_template.py` — Passive, Full-State Feedback + Integral, and Full-Order Observer + Integral controller implementations.
- `simulator/run_sim.py` — Real-time 3D MuJoCo viewer & headless runner (supports reference steps and external push disturbances).
- `simulator/compare_controllers.py` — Quantitative comparison of Pole Placement vs. LQR (Full-State and Observer-based) with automated plotting.
- `results/` — Simulation plots (`sim_passive.png`, `comparison_pp_vs_lqr.png`, `observer_estimation.png`).
- `report/` — Final project report and presentation files.

## Physical Parameters
| Parameter | Symbol | Value | Unit |
|---|---|---|---|
| Chassis (body) mass | $M_b$ | `2.0` | kg |
| Chassis CoM height above axle | $l$ | `0.18` | m |
| Chassis pitch inertia (about CoM, y-axis) | $I_b$ | `0.016067` | kg·m² |
| Single wheel mass | $m_w$ | `0.25` | kg |
| Total wheel mass ($2 m_w$) | $M_w$ | `0.50` | kg |
| Wheel radius | $R_w$ | `0.05` | m |
| Single wheel rotational inertia (about axle) | $I_w$ | `0.0003125` | kg·m² |
| Track width | $W$ | `0.24` | m |
| Gravity | $g$ | `9.81` | m/s² |
| Motor torque limit (per wheel) | $\tau_{\max}$ | `±3.0` (total `±6.0`) | N·m |

## Quick Start (Python / MuJoCo)
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 1. Passive (uncontrolled) open-loop test
python simulator/run_sim.py --mode passive --init-angle 0.08 --duration 5.0

# 2. Pole Placement + Observer + Integral (0.5 m step @ 1.5 s, 2 N push @ 4.0 s)
python simulator/run_sim.py --mode pp_obs --init-angle 0.08 --x-ref 0.5 --push-time 4.0 --push-force 2.0 --duration 7.0

# 3. LQR + Integral
python simulator/run_sim.py --mode lqr --init-angle 0.08 --x-ref 0.5 --push-time 4.0 --push-force 2.0 --duration 7.0

# 4. Run full comparison & generate plots
python simulator/compare_controllers.py
```
