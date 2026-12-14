"""
Real-time 3D MuJoCo Simulator for EEE 4525 Two-Wheeled Self-Balancing Robot.

Usage:
  Live 3D viewer (passive test - robot falls over):
      python simulator/run_sim.py --mode passive --init-angle 0.08

  Headless simulation (saves plots to results/):
      python simulator/run_sim.py --mode passive --init-angle 0.08 --headless --duration 2.0

  With external push disturbance (e.g., 3 N push at t = 2.0 s for 0.1 s):
      python simulator/run_sim.py --mode passive --push-time 2.0 --push-force 3.0
"""

import argparse
import math
import time
from pathlib import Path

import matplotlib.pyplot as plt
import mujoco
import mujoco.viewer
import numpy as np

from controller_template import (
    KI_LQR,
    KI_PP,
    K_LQR,
    K_PP,
    L_LTR,
    L_OBS,
    ObserverIntegralController,
    PassiveController,
    StateFeedbackController,
)


MODEL_PATH = Path(__file__).resolve().parent / "self_balancing_robot.xml"
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
WHEEL_RADIUS = 0.05  # m


def quat_to_pitch(q: np.ndarray) -> float:
    """Convert MuJoCo quaternion [w, x, y, z] to pitch angle theta (rad) about +y."""
    w, x, y, z = q
    sinp = 2.0 * (w * y - z * x)
    sinp = max(-1.0, min(1.0, sinp))
    return math.asin(sinp)


def set_initial_pitch(data: mujoco.MjData, theta0: float):
    """Set initial chassis pitch angle theta0 (rad) around the y-axis."""
    # Quaternion for rotation by theta0 about y-axis: [cos(theta/2), 0, sin(theta/2), 0]
    data.qpos[0:3] = [0.0, 0.0, WHEEL_RADIUS]
    data.qpos[3:7] = [math.cos(theta0 / 2.0), 0.0, math.sin(theta0 / 2.0), 0.0]
    data.qvel[:] = 0.0


def read_state_and_sensors(model: mujoco.MjModel, data: mujoco.MjData):
    """Extract 4D state [x, x_dot, theta, theta_dot] and simulated sensor readings."""
    chassis_pos_x = float(data.qpos[0])
    chassis_vel_x = float(data.qvel[0])
    theta = quat_to_pitch(data.qpos[3:7])
    theta_dot = float(data.qvel[4])  # angular velocity around y-axis

    state = np.array([chassis_pos_x, chassis_vel_x, theta, theta_dot], dtype=float)

    # Read MuJoCo sensors by name
    phi_l = float(data.sensor("left_wheel_pos").data[0])
    phi_r = float(data.sensor("right_wheel_pos").data[0])
    dphi_l = float(data.sensor("left_wheel_vel").data[0])
    dphi_r = float(data.sensor("right_wheel_vel").data[0])
    gyro_y = float(data.sensor("imu_gyro").data[1])

    sensors = {
        "wheel_angle": 0.5 * (phi_l + phi_r),
        "wheel_vel": 0.5 * (dphi_l + dphi_r),
        "pitch_angle": theta,
        "pitch_rate": gyro_y,
    }
    return state, sensors


def save_plots(history: dict, mode: str):
    """Save time-domain response plots to results/."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    t = np.array(history["t"])
    states = np.array(history["state"])
    tau = np.array(history["tau"])

    fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)
    fig.suptitle(f"Self-Balancing Robot MuJoCo Simulation ({mode})")

    axes[0].plot(t, np.rad2deg(states[:, 2]), lw=1.8, color="#1f5a99")
    axes[0].set_ylabel("Pitch Angle (deg)")
    axes[0].grid(True, alpha=0.35)

    axes[1].plot(t, states[:, 0], lw=1.8, color="#2e8b57")
    axes[1].set_ylabel("Position x (m)")
    axes[1].grid(True, alpha=0.35)

    axes[2].plot(t, tau, lw=1.8, color="#d95f02")
    axes[2].set_ylabel("Total Torque (N*m)")
    axes[2].set_xlabel("Time (s)")
    axes[2].grid(True, alpha=0.35)

    plt.tight_layout()
    out_path = RESULTS_DIR / f"sim_{mode}.png"
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"[INFO] Plot saved to: {out_path}")


def run_simulation(
    mode: str = "passive",
    duration: float = 6.0,
    init_angle: float = 0.08,
    x_ref: float = 0.0,
    push_time: float = -1.0,
    push_force: float = 0.0,
    push_dur: float = 0.1,
    headless: bool = False,
):
    model = mujoco.MjModel.from_xml_path(str(MODEL_PATH))
    data = mujoco.MjData(model)
    dt = model.opt.timestep

    set_initial_pitch(data, init_angle)
    mujoco.mj_forward(model, data)

    # Select controller
    if mode == "passive":
        controller = PassiveController()
    elif mode == "pp":
        controller = StateFeedbackController(K_PP, KI_PP, x_ref=x_ref)
    elif mode == "pp_obs":
        controller = ObserverIntegralController(K_PP, KI_PP, L_OBS, x_ref=x_ref)
    elif mode == "lqr":
        controller = StateFeedbackController(K_LQR, KI_LQR, x_ref=x_ref)
    elif mode == "lqr_obs":
        controller = ObserverIntegralController(K_LQR, KI_LQR, L_OBS, x_ref=x_ref)
    elif mode == "lqr_ltr":
        controller = ObserverIntegralController(K_LQR, KI_LQR, L_LTR, x_ref=x_ref)
    else:
        raise ValueError(f"Unknown mode '{mode}'. Choose from: passive, pp, pp_obs, lqr, lqr_obs, lqr_ltr.")

    controller.reset()
    chassis_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "chassis")

    history = {"t": [], "state": [], "tau": []}

    def step_once():
        t = data.time
        state, sensors = read_state_and_sensors(model, data)

        # Compute total torque and split equally between left & right wheels
        tau_total = controller.compute_torque(t, state, sensors, dt)
        tau_wheel = np.clip(0.5 * tau_total, -3.0, 3.0)
        data.ctrl[0] = tau_wheel
        data.ctrl[1] = tau_wheel

        # Optional external horizontal disturbance force on chassis (+x direction)
        data.xfrc_applied[chassis_id, :] = 0.0
        if push_time >= 0.0 and push_time <= t <= (push_time + push_dur):
            data.xfrc_applied[chassis_id, 0] = push_force

        mujoco.mj_step(model, data)

        history["t"].append(t)
        history["state"].append(state.copy())
        history["tau"].append(2.0 * tau_wheel)

    if headless:
        n_steps = int(duration / dt)
        for _ in range(n_steps):
            step_once()
    else:
        print("[INFO] Launching MuJoCo 3D viewer... Close the window to finish and save plots.")
        with mujoco.viewer.launch_passive(model, data) as viewer:
            viewer.cam.distance = 1.6
            viewer.cam.azimuth = 135
            viewer.cam.elevation = -18
            viewer.cam.lookat[:] = [0.0, 0.0, 0.2]

            while viewer.is_running() and (duration <= 0 or data.time < duration):
                step_start = time.perf_counter()
                step_once()
                viewer.cam.lookat[0] = data.qpos[0]
                viewer.sync()

                elapsed = time.perf_counter() - step_start
                if elapsed < dt:
                    time.sleep(dt - elapsed)

            if viewer.is_running():
                print("[INFO] Simulation duration reached. Close the 3D window when you are done inspecting.")
                while viewer.is_running():
                    viewer.sync()
                    time.sleep(0.02)

    save_plots(history, mode)
    final_state = history["state"][-1]
    print(
        f"[DONE] Simulated {data.time:.2f} s | "
        f"Initial pitch: {math.degrees(init_angle):.1f} deg -> "
        f"Final pitch: {math.degrees(final_state[2]):.1f} deg | "
        f"Final x: {final_state[0]:.3f} m"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="EEE 4525 Self-Balancing Robot MuJoCo Simulator")
    parser.add_argument("--mode", type=str, default="passive", help="Mode: passive, pp, pp_obs, lqr, lqr_obs")
    parser.add_argument("--duration", type=float, default=6.0, help="Simulation duration in seconds")
    parser.add_argument("--init-angle", type=float, default=0.08, help="Initial pitch angle in radians (~4.6 deg)")
    parser.add_argument("--x-ref", type=float, default=0.0, help="Target position reference x_ref (m) applied at t=1.5s")
    parser.add_argument("--push-time", type=float, default=-1.0, help="Time (s) to apply horizontal push disturbance")
    parser.add_argument("--push-force", type=float, default=0.0, help="Horizontal push force (N)")
    parser.add_argument("--headless", action="store_true", help="Run without opening 3D GUI window")
    args = parser.parse_args()

    run_simulation(
        mode=args.mode,
        duration=args.duration,
        init_angle=args.init_angle,
        x_ref=args.x_ref,
        push_time=args.push_time,
        push_force=args.push_force,
        headless=args.headless,
    )
