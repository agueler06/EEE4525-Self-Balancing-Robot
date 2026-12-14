"""
Comparison script for EEE 4525 Project (Step 8 & Step 9):
Runs Pole Placement (+ Integral + Observer) and LQR (+ Integral + Observer)
in the 3D MuJoCo physics simulator under the exact same scenario and generates:
  1. results/comparison_pp_vs_lqr.png  (Pitch, Position, Motor Torque)
  2. results/observer_estimation.png   (True vs. Observer-Estimated States)
  3. Quantitative performance summary table in the terminal.
"""

import math
from pathlib import Path

import matplotlib.pyplot as plt
import mujoco
import numpy as np

from controller_template import (
    KI_LQR,
    KI_PP,
    K_LQR,
    K_PP,
    L_OBS,
    ObserverIntegralController,
    StateFeedbackController,
)
from run_sim import MODEL_PATH, RESULTS_DIR, read_state_and_sensors, set_initial_pitch


def run_headless_trace(controller, duration=9.0, init_angle=0.08, push_time=5.0, push_force=2.0, push_dur=0.1):
    model = mujoco.MjModel.from_xml_path(str(MODEL_PATH))
    data = mujoco.MjData(model)
    dt = model.opt.timestep

    set_initial_pitch(data, init_angle)
    mujoco.mj_forward(model, data)
    controller.reset()

    chassis_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "chassis")
    n_steps = int(duration / dt)

    t_arr = np.zeros(n_steps)
    x_arr = np.zeros((n_steps, 4))
    xhat_arr = np.zeros((n_steps, 4))
    tau_arr = np.zeros(n_steps)

    for i in range(n_steps):
        t = data.time
        state, sensors = read_state_and_sensors(model, data)
        tau_total = controller.compute_torque(t, state, sensors, dt)
        tau_wheel = np.clip(0.5 * tau_total, -3.0, 3.0)
        data.ctrl[0] = tau_wheel
        data.ctrl[1] = tau_wheel

        data.xfrc_applied[chassis_id, :] = 0.0
        if push_time >= 0.0 and push_time <= t <= (push_time + push_dur):
            data.xfrc_applied[chassis_id, 0] = push_force

        mujoco.mj_step(model, data)

        t_arr[i] = t
        x_arr[i] = state
        if hasattr(controller, "x_hat"):
            xhat_arr[i] = controller.x_hat
        tau_arr[i] = 2.0 * tau_wheel

    return t_arr, x_arr, xhat_arr, tau_arr


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    x_ref = 0.5
    duration = 9.0
    push_time = 5.0
    push_force = 2.0

    configs = [
        ("Pole Placement (Full State)", StateFeedbackController(K_PP, KI_PP, x_ref=x_ref)),
        ("Pole Placement + Observer", ObserverIntegralController(K_PP, KI_PP, L_OBS, x_ref=x_ref)),
        ("LQR (Full State)", StateFeedbackController(K_LQR, KI_LQR, x_ref=x_ref)),
        ("LQR + Observer", ObserverIntegralController(K_LQR, KI_LQR, L_OBS, x_ref=x_ref)),
    ]

    results = {}
    print(f"{'Controller':<28} | {'Peak |theta| (deg)':>18} | {'Final x (m)':>11} | {'Peak |tau| (Nm)':>15} | {'RMS tau (Nm)':>12}")
    print("-" * 96)

    for name, ctrl in configs:
        t, x, xhat, tau = run_headless_trace(
            ctrl, duration=duration, init_angle=0.08, push_time=push_time, push_force=push_force
        )
        results[name] = (t, x, xhat, tau)
        peak_deg = float(np.max(np.abs(np.rad2deg(x[:, 2]))))
        final_x = float(x[-1, 0])
        peak_tau = float(np.max(np.abs(tau)))
        rms_tau = float(np.sqrt(np.mean(tau**2)))
        print(f"{name:<28} | {peak_deg:>18.2f} | {final_x:>11.3f} | {peak_tau:>15.3f} | {rms_tau:>12.3f}")

    # Plot 1: Pole Placement vs LQR comparison (both Full-State and Observer)
    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    fig.suptitle("MuJoCo High-Fidelity Verification: Pole Placement vs. LQR (0.5 m step @ 1.5 s, 2 N push @ 5.0 s)")

    styles = {
        "Pole Placement (Full State)": ("#1f5a99", "-", 1.8),
        "Pole Placement + Observer": ("#4ea3f1", "--", 1.5),
        "LQR (Full State)": ("#d95f02", "-", 1.8),
        "LQR + Observer": ("#f29e4c", "--", 1.5),
    }

    for name, (t, x, _, tau) in results.items():
        color, ls, lw = styles[name]
        axes[0].plot(t, np.rad2deg(x[:, 2]), color=color, linestyle=ls, lw=lw, label=name)
        axes[1].plot(t, x[:, 0], color=color, linestyle=ls, lw=lw, label=name)
        axes[2].plot(t, tau, color=color, linestyle=ls, lw=lw, label=name)

    axes[1].axhline(x_ref, color="black", linestyle=":", lw=1.0, label="Reference (0.5 m)")
    for ax in axes:
        ax.axvline(push_time, color="red", linestyle=":", alpha=0.5, lw=1.0)
        ax.grid(True, alpha=0.3)

    axes[0].set_ylabel("Pitch Angle (deg)")
    axes[0].legend(loc="upper right", fontsize=8.5, ncol=2)
    axes[1].set_ylabel("Position x (m)")
    axes[2].set_ylabel("Total Torque (N*m)")
    axes[2].set_xlabel("Time (s)")

    plt.tight_layout()
    comp_path = RESULTS_DIR / "comparison_pp_vs_lqr.png"
    plt.savefig(comp_path, dpi=180)
    plt.close(fig)
    print(f"\n[INFO] Saved comparison plot: {comp_path}")

    # Plot 2: Observer estimation accuracy (True vs Estimated unmeasured velocities)
    t, x_true, x_hat, _ = results["LQR + Observer"]
    fig2, axes2 = plt.subplots(2, 1, figsize=(9, 5.5), sharex=True)
    fig2.suptitle("Full-Order Luenberger Observer Verification (LQR + Observer in MuJoCo)")

    axes2[0].plot(t, x_true[:, 1], label="True Velocity x_dot", color="#1f5a99", lw=1.8)
    axes2[0].plot(t, x_hat[:, 1], "--", label="Estimated x_dot_hat", color="#d95f02", lw=1.6)
    axes2[0].set_ylabel("Linear Velocity (m/s)")
    axes2[0].legend()
    axes2[0].grid(True, alpha=0.3)

    axes2[1].plot(t, np.rad2deg(x_true[:, 3]), label="True Pitch Rate theta_dot", color="#1f5a99", lw=1.8)
    axes2[1].plot(t, np.rad2deg(x_hat[:, 3]), "--", label="Estimated theta_dot_hat", color="#d95f02", lw=1.6)
    axes2[1].set_ylabel("Pitch Rate (deg/s)")
    axes2[1].set_xlabel("Time (s)")
    axes2[1].legend()
    axes2[1].grid(True, alpha=0.3)

    plt.tight_layout()
    obs_path = RESULTS_DIR / "observer_estimation.png"
    plt.savefig(obs_path, dpi=180)
    plt.close(fig2)
    print(f"[INFO] Saved observer plot:   {obs_path}")


if __name__ == "__main__":
    main()
