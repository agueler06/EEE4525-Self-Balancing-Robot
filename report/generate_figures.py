"""
Generates all figures and quantitative metrics used in the final project report.

Run (from project root):
    .venv\\Scripts\\python.exe report\\generate_figures.py

Outputs:
    report/figures/*.png
    report/figures/metrics.json
"""

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "simulator"))

from controller_template import (  # noqa: E402
    KI_LQR,
    KI_PP,
    K_LQR,
    K_PP,
    L_OBS,
    ObserverIntegralController,
    PassiveController,
    StateFeedbackController,
    get_linear_model,
)
from run_sim import MODEL_PATH, read_state_and_sensors, set_initial_pitch  # noqa: E402

FIG = ROOT / "report" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 10,
    "axes.titlesize": 10.5,
    "axes.labelsize": 10,
    "legend.fontsize": 8.5,
    "figure.dpi": 110,
})

C_PP = "#1f5a99"
C_PPO = "#5aa6e8"
C_LQR = "#c9501c"
C_LQRO = "#f0a052"
C_PASS = "#555555"

A, B, C = get_linear_model()
Cr = np.array([1.0, 0, 0, 0])
Aa = np.block([[A, np.zeros((4, 1))], [-Cr.reshape(1, 4), np.zeros((1, 1))]])
Ba = np.concatenate([B, [0.0]])
Ka_pp = np.concatenate([K_PP, [KI_PP]])
Ka_lqr = np.concatenate([K_LQR, [KI_LQR]])
Q_LQR = np.diag([10.0, 1.0, 100.0, 10.0, 5.0])
R_LQR = 25.0


# ----------------------------------------------------------------------------
# Small numerical helpers (no SciPy needed)
# ----------------------------------------------------------------------------
def lyap(Acl, Q):
    """Solve Acl' P + P Acl = -Q."""
    n = Acl.shape[0]
    I = np.eye(n)
    M = np.kron(I, Acl.T) + np.kron(Acl.T, I)
    P = np.linalg.solve(M, -Q.reshape(-1, order="F")).reshape(n, n, order="F")
    return 0.5 * (P + P.T)


def care(Am, Bm, Q, R):
    """Continuous algebraic Riccati equation via Hamiltonian eigen-decomposition."""
    n = Am.shape[0]
    Bm = Bm.reshape(n, -1)
    Rinv = np.linalg.inv(np.atleast_2d(R))
    H = np.block([[Am, -Bm @ Rinv @ Bm.T], [-Q, -Am.T]])
    w, V = np.linalg.eig(H)
    Vs = V[:, w.real < 0]
    P = np.real(Vs[n:, :] @ np.linalg.inv(Vs[:n, :]))
    P = 0.5 * (P + P.T)
    K = Rinv @ Bm.T @ P
    return P, K.reshape(-1)


def rk4(f, x0, t):
    x = np.zeros((len(t), len(x0)))
    x[0] = x0
    for i in range(len(t) - 1):
        h = t[i + 1] - t[i]
        k1 = f(t[i], x[i])
        k2 = f(t[i] + h / 2, x[i] + h / 2 * k1)
        k3 = f(t[i] + h / 2, x[i] + h / 2 * k2)
        k4 = f(t[i] + h, x[i] + h * k3)
        x[i + 1] = x[i] + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return x


# ----------------------------------------------------------------------------
# MuJoCo simulation helper
# ----------------------------------------------------------------------------
def simulate(controller, duration=12.0, init_angle=0.08, push_time=-1.0, push_force=0.0,
             push_dur=0.1, mass_scale=1.0, record_xhat=False):
    model = mujoco.MjModel.from_xml_path(str(MODEL_PATH))
    chassis_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "chassis")
    if mass_scale != 1.0:
        model.body_mass[chassis_id] *= mass_scale
        model.body_inertia[chassis_id] *= mass_scale
    data = mujoco.MjData(model)
    dt = model.opt.timestep
    set_initial_pitch(data, init_angle)
    mujoco.mj_forward(model, data)
    controller.reset()

    n = int(round(duration / dt))
    T = np.zeros(n)
    X = np.zeros((n, 4))
    XH = np.zeros((n, 4))
    U = np.zeros(n)
    fallen = False
    for i in range(n):
        t = data.time
        state, sensors = read_state_and_sensors(model, data)
        tau = controller.compute_torque(t, state, sensors, dt)
        tw = float(np.clip(0.5 * tau, -3.0, 3.0))
        data.ctrl[0] = tw
        data.ctrl[1] = tw
        data.xfrc_applied[chassis_id, :] = 0.0
        if push_time >= 0 and push_time <= t <= push_time + push_dur:
            data.xfrc_applied[chassis_id, 0] = push_force
        mujoco.mj_step(model, data)
        T[i] = t
        X[i] = state
        U[i] = 2 * tw
        if record_xhat and hasattr(controller, "x_hat"):
            XH[i] = controller.x_hat
        if abs(state[2]) > math.radians(60):
            fallen = True
            T, X, XH, U = T[: i + 1], X[: i + 1], XH[: i + 1], U[: i + 1]
            break
    return T, X, XH, U, fallen


def make_controllers(x_ref=0.5, step_time=1.5):
    return {
        "PP": StateFeedbackController(K_PP, KI_PP, x_ref=x_ref, ref_step_time=step_time),
        "PP+Obs": ObserverIntegralController(K_PP, KI_PP, L_OBS, x_ref=x_ref, ref_step_time=step_time),
        "LQR": StateFeedbackController(K_LQR, KI_LQR, x_ref=x_ref, ref_step_time=step_time),
        "LQR+Obs": ObserverIntegralController(K_LQR, KI_LQR, L_LTR, x_ref=x_ref, ref_step_time=step_time),
    }


STYLE = {
    "PP": dict(color=C_PP, ls="-", lw=1.7, label="Pole placement (full state)"),
    "PP+Obs": dict(color=C_PPO, ls="--", lw=1.5, label="Pole placement + Luenberger obs."),
    "LQR": dict(color=C_LQR, ls="-", lw=1.7, label="LQR (full state)"),
    "LQR+Obs": dict(color=C_LQRO, ls="--", lw=1.5, label="LQR + LTR observer"),
}


def step_metrics(T, X, U, x_ref, t0, t_end):
    m = (T >= t0) & (T < t_end)
    t = T[m] - t0
    x = X[m, 0]
    x_start = x[0]
    span = x_ref - x_start
    y = (x - x_start) / span
    try:
        t10 = t[np.argmax(y >= 0.1)]
        t90 = t[np.argmax(y >= 0.9)]
        tr = float(t90 - t10)
    except Exception:
        tr = float("nan")
    os_pct = float(max(0.0, (np.max(y) - 1.0) * 100))
    band = np.abs(x - x_ref) > 0.02 * abs(span)
    ts = float(t[np.where(band)[0][-1]] if band.any() else 0.0)
    under = float(max(0.0, -np.min(y) * 100))
    return dict(rise_time=tr, overshoot=os_pct, settling_time=ts, undershoot=under,
                peak_theta_deg=float(np.max(np.abs(np.rad2deg(X[m, 2])))),
                peak_tau=float(np.max(np.abs(U[m]))),
                rms_tau=float(np.sqrt(np.mean(U[m] ** 2))))


metrics = {}

# ----------------------------------------------------------------------------
# 1. Analytical numbers (eigenvalues, ranks, LQR check, Lyapunov)
# ----------------------------------------------------------------------------
ctrb = np.column_stack([np.linalg.matrix_power(A, k) @ B for k in range(4)])
obsv = np.vstack([C @ np.linalg.matrix_power(A, k) for k in range(4)])
ctrb_a = np.column_stack([np.linalg.matrix_power(Aa, k) @ Ba for k in range(5)])
P_lqr, K_lqr_check = care(Aa, Ba, Q_LQR, R_LQR)
# LTR-tuned observer (Doyle-Stein Loop Transfer Recovery for unmodeled joint friction)
_, L_LTR_flat = care(A.T, C.T, 100.0 * np.outer(B, B) + 1e-2 * np.eye(4), 1e-4 * np.eye(2))
L_LTR = L_LTR_flat.reshape(2, 4).T
P_lyap = lyap(Aa - np.outer(Ba, Ka_pp), np.eye(5))
P_lyap_lqr = lyap(Aa - np.outer(Ba, Ka_lqr), np.eye(5))
metrics["L_ltr"] = L_LTR.tolist()
metrics["eig_obs_ltr"] = [complex(v) for v in np.linalg.eigvals(A - L_LTR @ C)]
metrics["A"] = A.tolist()
metrics["B"] = B.tolist()
metrics["eig_A"] = sorted(np.linalg.eigvals(A).real.tolist())
metrics["rank_ctrb"] = int(np.linalg.matrix_rank(ctrb))
metrics["rank_obsv"] = int(np.linalg.matrix_rank(obsv))
metrics["rank_ctrb_aug"] = int(np.linalg.matrix_rank(ctrb_a))
metrics["cond_ctrb"] = float(np.linalg.cond(ctrb))
metrics["K_lqr_python_check"] = K_lqr_check.tolist()
metrics["eig_cl_pp"] = [complex(v) for v in np.linalg.eigvals(Aa - np.outer(Ba, Ka_pp))]
metrics["eig_cl_lqr"] = [complex(v) for v in np.linalg.eigvals(Aa - np.outer(Ba, Ka_lqr))]
metrics["eig_obs"] = [complex(v) for v in np.linalg.eigvals(A - L_OBS @ C)]
metrics["eig_P_lyap_pp"] = sorted(np.linalg.eigvalsh(P_lyap).tolist())
metrics["eig_P_lyap_lqr"] = sorted(np.linalg.eigvalsh(P_lyap_lqr).tolist())
# single-input/output open loop transfer-like quantity: pendulum time constant
metrics["unstable_pole"] = float(max(np.linalg.eigvals(A).real))

# ----------------------------------------------------------------------------
# 2. Schematic / free-body diagram
# ----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(5.6, 4.6))
th = math.radians(16)
Rw, l, H = 0.5, 1.75, 3.0
cx, cy = 0.0, Rw
ax.plot([-2.2, 3.0], [0, 0], color="k", lw=1.2)
for xx in np.arange(-2.2, 3.0, 0.22):
    ax.plot([xx, xx - 0.15], [0, -0.15], color="k", lw=0.6)
ux, uz = math.sin(th), math.cos(th)
nx, nz = math.cos(th), -math.sin(th)
w = 0.45
pts = [(cx - w * nx, cy - w * nz), (cx + w * nx, cy + w * nz),
       (cx + w * nx + H * ux, cy + w * nz + H * uz), (cx - w * nx + H * ux, cy - w * nz + H * uz)]
ax.add_patch(Polygon(pts, closed=True, fc="#c9dbef", ec=C_PP, lw=1.6, zorder=2))
ax.add_patch(Circle((cx, cy), Rw, fc="#3a3a3a", ec="k", lw=1.2, zorder=3))
ax.add_patch(Circle((cx, cy), 0.07, fc="white", ec="k", zorder=4))
ax.plot([cx, cx], [cy, cy + H + 0.3], "k--", lw=0.9)
gx, gz = cx + l * ux, cy + l * uz
ax.add_patch(Circle((gx, gz), 0.11, fc="white", ec="k", lw=1.2, zorder=5))
ax.add_patch(Polygon([(gx, gz), (gx + 0.11, gz), (gx, gz + 0.11)], fc="k", zorder=6))
ax.add_patch(Polygon([(gx, gz), (gx - 0.11, gz), (gx, gz - 0.11)], fc="k", zorder=6))
ax.annotate("", xy=(gx, gz - 0.95), xytext=(gx, gz - 0.13),
            arrowprops=dict(arrowstyle="-|>", color="#b22222", lw=1.5))
ax.text(gx + 0.08, gz - 0.85, r"$M_b g$", color="#b22222", fontsize=11)
ax.text(gx + 0.2, gz + 0.12, r"CoM ($M_b,\ I_b$)", fontsize=10)
off = -0.62
ax.annotate("", xy=(cx + l * ux + off * nx, cy + l * uz + off * nz), xytext=(cx + off * nx, cy + off * nz),
            arrowprops=dict(arrowstyle="<->", color="k", lw=1.0))
ax.text(cx + 0.5 * l * ux + off * nx - 0.32, cy + 0.5 * l * uz + off * nz, r"$l$", fontsize=12)
ax.add_patch(Arc((cx, cy), 2.4, 2.4, theta1=90 - math.degrees(th), theta2=90, color="k", lw=1.0))
ax.text(cx + 0.18, cy + 1.32, r"$\theta$", fontsize=13)
ax.add_patch(Arc((cx, cy), 0.75, 0.75, theta1=200, theta2=330, color="#2e7d32", lw=1.6))
ax.annotate("", xy=(cx + 0.34, cy - 0.17), xytext=(cx + 0.3, cy - 0.24),
            arrowprops=dict(arrowstyle="-|>", color="#2e7d32", lw=1.4))
ax.text(cx + 0.45, cy - 0.45, r"$\tau$", color="#2e7d32", fontsize=13)
ax.annotate("", xy=(cx + 1.4, -0.45), xytext=(cx, -0.45), arrowprops=dict(arrowstyle="-|>", color="k", lw=1.2))
ax.plot([cx, cx], [-0.3, -0.6], "k", lw=1.0)
ax.text(cx + 1.45, -0.55, r"$x$", fontsize=12)
ax.annotate("", xy=(cx - Rw, cy), xytext=(cx, cy), arrowprops=dict(arrowstyle="-", color="white", lw=1.0), zorder=6)
ax.text(cx - 0.98, cy + 0.08, r"$R_w$", fontsize=11)
ax.text(cx - 2.05, 0.15, r"$M_w,\ I_w$ (2 wheels)", fontsize=9.5)
ax.annotate("", xy=(2.55, 2.6), xytext=(2.55, 3.4), arrowprops=dict(arrowstyle="-|>", color="k"))
ax.text(2.65, 2.9, r"$g$", fontsize=12)
ax.set_xlim(-2.3, 3.1)
ax.set_ylim(-0.8, 4.2)
ax.set_aspect("equal")
ax.axis("off")
plt.tight_layout()
plt.savefig(FIG / "fig_schematic.png", dpi=220)
plt.close(fig)

# ----------------------------------------------------------------------------
# 3. Control architecture block diagram
# ----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 3.1))
ax.set_xlim(0, 14)
ax.set_ylim(0, 6)
ax.axis("off")


def box(x, y, w, h, text, fc="#eaf1fa", ec=C_PP):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.15", fc=fc, ec=ec, lw=1.3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=9.5)


def arrow(p, q, text=None, tp=None, ha="center"):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", lw=1.1, color="k"))
    if text:
        ax.text(*(tp if tp else ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 0.2)), text, ha=ha, fontsize=9.5)


def sumj(x, y):
    ax.add_patch(Circle((x, y), 0.25, fc="white", ec="k", lw=1.1))
    ax.text(x, y, "Σ", ha="center", va="center", fontsize=8.5)


sumj(1.5, 4.3)
arrow((0.2, 4.3), (1.25, 4.3), r"$r$", (0.55, 4.5))
box(2.2, 3.8, 1.6, 1.0, r"$\int dt$")
arrow((1.75, 4.3), (2.2, 4.3))
box(4.6, 3.8, 1.3, 1.0, r"$-K_i$")
arrow((3.8, 4.3), (4.6, 4.3), r"$x_i$", (4.2, 4.5))
sumj(6.7, 4.3)
arrow((5.9, 4.3), (6.45, 4.3))
box(7.6, 3.6, 3.0, 1.4, "Robot (MuJoCo)\nnonlinear plant", fc="#fbe9dc", ec=C_LQR)
arrow((6.95, 4.3), (7.6, 4.3), r"$u=\tau$", (7.27, 4.5))
arrow((10.6, 4.3), (13.6, 4.3), r"$y=[x,\ \theta]^T$", (12.2, 4.5))
box(7.6, 0.6, 3.0, 1.3, "Luenberger observer\n" + r"$\dot{\hat{x}}=A\hat{x}+Bu+L(y-C\hat{x})$", fc="#e8f5e9", ec="#2e7d32")
ax.plot([12.6, 12.6], [4.3, 1.25], "k", lw=1.1)
arrow((12.6, 1.25), (10.6, 1.25))
ax.plot([7.2, 7.2], [4.3, 2.4], "k", lw=1.1)
ax.plot([7.2, 9.1], [2.4, 2.4], "k", lw=1.1)
arrow((9.1, 2.4), (9.1, 1.9))
box(4.6, 0.75, 1.3, 1.0, r"$-K$")
arrow((7.6, 1.25), (5.9, 1.25), r"$\hat{x}$", (6.75, 1.45))
ax.plot([4.6, 3.9], [1.25, 1.25], "k", lw=1.1)
ax.plot([3.9, 3.9], [1.25, 2.9], "k", lw=1.1)
ax.plot([3.9, 6.7], [2.9, 2.9], "k", lw=1.1)
arrow((6.7, 2.9), (6.7, 4.05))
ax.plot([12.9, 12.9], [4.3, 5.5], "k", lw=1.1)
ax.plot([12.9, 1.5], [5.5, 5.5], "k", lw=1.1)
arrow((1.5, 5.5), (1.5, 4.55))
ax.text(1.62, 4.75, "−", fontsize=11)
ax.text(12.95, 5.0, r"$x$", fontsize=9.5)
plt.tight_layout()
plt.savefig(FIG / "fig_block_diagram.png", dpi=220)
plt.close(fig)

# ----------------------------------------------------------------------------
# 4. Open-loop validation: linear model vs. MuJoCo
# ----------------------------------------------------------------------------
T, X, _, U, _ = simulate(PassiveController(), duration=1.2, init_angle=0.02)
t_lin = np.linspace(0, 1.2, 1201)
xl = rk4(lambda t, x: A @ x, np.array([0, 0, 0.02, 0]), t_lin)
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8))
axs[0].plot(T, np.rad2deg(X[:, 2]), color=C_LQR, lw=1.8, label="MuJoCo (nonlinear)")
axs[0].plot(t_lin, np.rad2deg(xl[:, 2]), "k--", lw=1.3, label="Linear model")
axs[0].set_xlim(0, 0.55)
axs[0].set_ylim(0, 70)
axs[0].set_xlabel("Time (s)")
axs[0].set_ylabel(r"Pitch angle $\theta$ (deg)")
axs[0].legend()
axs[0].grid(alpha=0.3)
axs[1].plot(T, X[:, 0] * 100, color=C_LQR, lw=1.8, label="MuJoCo (nonlinear)")
axs[1].plot(t_lin, xl[:, 0] * 100, "k--", lw=1.3, label="Linear model")
axs[1].set_xlim(0, 0.55)
axs[1].set_ylim(-14, 1)
axs[1].set_xlabel("Time (s)")
axs[1].set_ylabel(r"Wheel position $x$ (cm)")
axs[1].grid(alpha=0.3)
plt.tight_layout()
plt.savefig(FIG / "fig_openloop_validation.png", dpi=220)
plt.close(fig)
# Fit the growth rate from MuJoCo data for small angles (theta < 10 deg)
mm = (np.abs(X[:, 2]) < math.radians(10)) & (T > 0.15)
grow = np.polyfit(T[mm], np.log(np.abs(X[mm, 2])), 1)[0]
metrics["mujoco_growth_rate"] = float(grow)

# ----------------------------------------------------------------------------
# 5. Pole maps
# ----------------------------------------------------------------------------
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.0))
sets = [
    (np.linalg.eigvals(A), "x", "k", "Open loop"),
    (np.array(metrics["eig_cl_pp"]), "o", C_PP, "Pole placement"),
    (np.array(metrics["eig_cl_lqr"]), "s", C_LQR, "LQR"),
    (np.array(metrics["eig_obs"]), "^", "#2e7d32", "Observer"),
]
for ax_i, (xlim, ylim) in zip(axs, [((-75, 15), (-4, 4)), ((-10, 12), (-3.5, 3.5))]):
    for vals, mk, col, lab in sets:
        ax_i.scatter(vals.real, vals.imag, marker=mk, s=46 if mk != "x" else 60,
                     facecolors="none" if mk in "os^" else col, edgecolors=col if mk in "os^" else None,
                     color=col if mk == "x" else None, linewidths=1.5, label=lab)
    ax_i.axvline(0, color="k", lw=0.8)
    ax_i.axhline(0, color="k", lw=0.5)
    ax_i.axvspan(0, xlim[1], color="#ffdddd", alpha=0.5)
    ax_i.set_xlim(*xlim)
    ax_i.set_ylim(*ylim)
    ax_i.set_xlabel("Real axis (1/s)")
    ax_i.grid(alpha=0.3)
axs[0].set_ylabel("Imaginary axis (rad/s)")
axs[0].set_title("(a) All poles")
axs[1].set_title("(b) Zoom near the imaginary axis")
axs[0].legend(loc="upper left", fontsize=7.5)
plt.tight_layout()
plt.savefig(FIG / "fig_poles.png", dpi=220)
plt.close(fig)

# ----------------------------------------------------------------------------
# 6. Passive (uncontrolled) MuJoCo test
# ----------------------------------------------------------------------------
T, X, _, U, _ = simulate(PassiveController(), duration=2.0, init_angle=0.08)
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6))
axs[0].plot(T, np.rad2deg(X[:, 2]), color=C_PASS, lw=1.8)
axs[0].set_xlabel("Time (s)")
axs[0].set_ylabel(r"$\theta$ (deg)")
axs[0].grid(alpha=0.3)
axs[1].plot(T, X[:, 0], color=C_PASS, lw=1.8)
axs[1].set_xlabel("Time (s)")
axs[1].set_ylabel(r"$x$ (m)")
axs[1].grid(alpha=0.3)
plt.tight_layout()
plt.savefig(FIG / "fig_passive.png", dpi=220)
plt.close(fig)

# ----------------------------------------------------------------------------
# 7. Main comparison: reference step + push disturbance
# ----------------------------------------------------------------------------
X_REF, T_STEP, T_PUSH, F_PUSH, DUR = 0.5, 1.5, 9.0, 4.0, 16.0
runs = {}
for name, ctrl in make_controllers(X_REF, T_STEP).items():
    runs[name] = simulate(ctrl, duration=DUR, init_angle=0.08, push_time=T_PUSH, push_force=F_PUSH,
                          record_xhat=True)
fig, axs = plt.subplots(3, 1, figsize=(7.2, 7.0), sharex=True)
for name, (T, X, XH, U, _) in runs.items():
    s = STYLE[name]
    axs[0].plot(T, X[:, 0], **s)
    axs[1].plot(T, np.rad2deg(X[:, 2]), **s)
    axs[2].plot(T, U, **s)
axs[0].plot([0, T_STEP, T_STEP, DUR], [0, 0, X_REF, X_REF], "k:", lw=1.1, label="Reference $r$")
for a_ in axs:
    a_.axvline(T_PUSH, color="#b22222", ls=":", lw=1.0)
    a_.grid(alpha=0.3)
axs[0].text(T_PUSH + 0.15, 0.60, f"{F_PUSH:.0f} N push", color="#b22222", fontsize=8.5, fontweight="bold")
axs[0].set_ylabel(r"Position $x$ (m)")
axs[1].set_ylabel(r"Pitch $\theta$ (deg)")
axs[2].set_ylabel(r"Torque $\tau$ (N·m)")
axs[2].set_ylim(-0.45, 0.55)
axs[2].set_xlabel("Time (s)")
axs[0].legend(ncol=2, loc="lower right", framealpha=0.92)
plt.tight_layout()
plt.savefig(FIG / "fig_comparison.png", dpi=220)
plt.close(fig)

metrics["comparison"] = {}
for name, (T, X, XH, U, fallen) in runs.items():
    sm = step_metrics(T, X, U, X_REF, T_STEP, T_PUSH)
    mp = (T >= T_PUSH)
    dev = float(np.max(np.abs(X[mp, 0] - X_REF)))
    band = np.abs(X[mp, 0] - X_REF) > 0.01
    rec = float(T[mp][np.where(band)[0][-1]] - T_PUSH) if band.any() else 0.0
    sm.update(dict(push_max_dev=dev, push_recovery=rec,
                   push_peak_theta=float(np.max(np.abs(np.rad2deg(X[mp, 2])))),
                   final_x=float(X[-1, 0]), fallen=bool(fallen),
                   rms_tau_total=float(np.sqrt(np.mean(U ** 2)))))
    # initial balancing transient (0 - 1.5 s)
    mi = T < T_STEP
    sm["init_peak_tau"] = float(np.max(np.abs(U[mi])))
    metrics["comparison"][name] = sm

# ----------------------------------------------------------------------------
# 8. Observer estimation accuracy (comparing Luenberger pole-placed vs LTR)
# ----------------------------------------------------------------------------
T_pp, X_pp, XH_pp, _, _ = runs["PP+Obs"]
T_lq, X_lq, XH_lq, _, _ = runs["LQR+Obs"]
fig, axs = plt.subplots(2, 2, figsize=(7.2, 4.3), sharex="col")
axs[0, 0].plot(T_pp, X_pp[:, 1], color=C_PP, lw=1.7, label=r"True $\dot{x}$")
axs[0, 0].plot(T_pp, XH_pp[:, 1], "--", color=C_LQR, lw=1.4, label=r"Estimated $\hat{\dot{x}}$")
axs[0, 0].set_title("(a) Pole-placed Luenberger observer")
axs[0, 0].set_ylabel("Velocity (m/s)")
axs[0, 0].legend(loc="upper right", fontsize=8)
axs[0, 0].grid(alpha=0.3)

axs[1, 0].plot(T_pp, np.rad2deg(X_pp[:, 3]), color=C_PP, lw=1.7, label=r"True $\dot{\theta}$")
axs[1, 0].plot(T_pp, np.rad2deg(XH_pp[:, 3]), "--", color=C_LQR, lw=1.4, label=r"Estimated $\hat{\dot{\theta}}$")
axs[1, 0].set_ylabel("Pitch rate (deg/s)")
axs[1, 0].set_xlabel("Time (s)")
axs[1, 0].legend(loc="upper right", fontsize=8)
axs[1, 0].grid(alpha=0.3)

axs[0, 1].plot(T_lq, X_lq[:, 1], color=C_PP, lw=1.7, label=r"True $\dot{x}$")
axs[0, 1].plot(T_lq, XH_lq[:, 1], "--", color="#2e7d32", lw=1.4, label=r"Estimated $\hat{\dot{x}}$ (LTR)")
axs[0, 1].set_title("(b) LTR observer (LQR)")
axs[0, 1].set_ylim(-0.35, 0.45)
axs[0, 1].legend(loc="upper right", fontsize=8)
axs[0, 1].grid(alpha=0.3)

axs[1, 1].plot(T_lq, np.rad2deg(X_lq[:, 3]), color=C_PP, lw=1.7, label=r"True $\dot{\theta}$")
axs[1, 1].plot(T_lq, np.rad2deg(XH_lq[:, 3]), "--", color="#2e7d32", lw=1.4, label=r"Estimated $\hat{\dot{\theta}}$ (LTR)")
axs[1, 1].set_xlabel("Time (s)")
axs[1, 1].set_ylim(-25, 25)
axs[1, 1].legend(loc="upper right", fontsize=8)
axs[1, 1].grid(alpha=0.3)

plt.tight_layout()
plt.savefig(FIG / "fig_observer.png", dpi=220)
plt.close(fig)
m_after = T_pp > 0.5
metrics["observer_rms_err_xdot"] = float(np.sqrt(np.mean((X_pp[m_after, 1] - XH_pp[m_after, 1]) ** 2)))
metrics["observer_rms_err_thetadot_deg"] = float(np.rad2deg(np.sqrt(np.mean((X_pp[m_after, 3] - XH_pp[m_after, 3]) ** 2))))
m_lq = T_lq > 0.5
metrics["ltr_rms_err_xdot"] = float(np.sqrt(np.mean((X_lq[m_lq, 1] - XH_lq[m_lq, 1]) ** 2)))
metrics["ltr_rms_err_thetadot_deg"] = float(np.rad2deg(np.sqrt(np.mean((X_lq[m_lq, 3] - XH_lq[m_lq, 3]) ** 2))))

# ----------------------------------------------------------------------------
# 9. Linear (design) model vs MuJoCo closed loop
# ----------------------------------------------------------------------------
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
for ax_i, (name, Ka) in zip(axs, [("PP", Ka_pp), ("LQR", Ka_lqr)]):
    Acl = Aa - np.outer(Ba, Ka)
    def f(t, z, Acl=Acl):
        r = X_REF if t >= T_STEP else 0.0
        return Acl @ z + np.array([0, 0, 0, 0, r])
    t_lin = np.linspace(0, T_PUSH, 4501)
    zl = rk4(f, np.array([0, 0, 0.08, 0, 0]), t_lin)
    T, X, _, _, _ = runs[name]
    m = T < T_PUSH
    ax_i.plot(T[m], X[m, 0], color=STYLE[name]["color"], lw=1.9, label="MuJoCo")
    ax_i.plot(t_lin, zl[:, 0], "k--", lw=1.2, label="Linear design model")
    ax_i.set_title("(a) Pole placement" if name == "PP" else "(b) LQR")
    ax_i.set_xlabel("Time (s)")
    ax_i.grid(alpha=0.3)
    err = np.interp(T[m], t_lin, zl[:, 0]) - X[m, 0]
    metrics[f"lin_vs_mujoco_rms_{name}"] = float(np.sqrt(np.mean(err ** 2)))
axs[0].set_ylabel(r"Position $x$ (m)")
axs[0].legend(loc="lower right")
plt.tight_layout()
plt.savefig(FIG / "fig_linear_vs_mujoco.png", dpi=220)
plt.close(fig)

# ----------------------------------------------------------------------------
# 10. Lyapunov function along MuJoCo trajectories (regulation, r = 0)
# ----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 2.7))
for name, Ka, P in [("PP", Ka_pp, P_lyap), ("LQR", Ka_lqr, P_lyap_lqr)]:
    ctrl = StateFeedbackController(K_LQR if name == "LQR" else K_PP, KI_LQR if name == "LQR" else KI_PP,
                                   x_ref=0.0, ref_step_time=0.0)
    model = mujoco.MjModel.from_xml_path(str(MODEL_PATH))
    data = mujoco.MjData(model)
    set_initial_pitch(data, 0.15)
    mujoco.mj_forward(model, data)
    dt = model.opt.timestep
    Vs, Ts = [], []
    for i in range(int(6.0 / dt)):
        st, sen = read_state_and_sensors(model, data)
        tau = ctrl.compute_torque(data.time, st, sen, dt)
        tw = float(np.clip(0.5 * tau, -3, 3))
        data.ctrl[:] = tw
        z = np.concatenate([st, [ctrl.int_error]])
        Vs.append(float(z @ P @ z))
        Ts.append(data.time)
        mujoco.mj_step(model, data)
    Vs = np.array(Vs)
    ax.semilogy(Ts, Vs / Vs[0], color=STYLE[name]["color"], lw=1.8,
                label=STYLE[name]["label"].replace(" (full state)", ""))
    metrics[f"lyap_V_monotonic_{name}"] = bool(np.all(np.diff(Vs) <= 1e-9 * Vs[0]))
    metrics[f"lyap_V_final_ratio_{name}"] = float(Vs[-1] / Vs[0])
ax.set_xlabel("Time (s)")
ax.set_ylabel(r"$V(t)/V(0)$")
ax.grid(alpha=0.3, which="both")
ax.legend()
plt.tight_layout()
plt.savefig(FIG / "fig_lyapunov.png", dpi=220)
plt.close(fig)

# ----------------------------------------------------------------------------
# 11. Robustness: max recoverable initial angle, max push, mass variation
# ----------------------------------------------------------------------------
def survives(name, init_angle=0.0, push=0.0, mass_scale=1.0):
    ctrl = make_controllers(0.0, 0.0)[name]
    T, X, _, _, fallen = simulate(ctrl, duration=12.0, init_angle=init_angle, push_time=1.0 if push else -1,
                                  push_force=push, mass_scale=mass_scale)
    return (not fallen) and abs(X[-1, 2]) < math.radians(3)


def bisect(fn, lo, hi, it=10):
    if not fn(lo):
        return lo
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        if fn(mid):
            lo = mid
        else:
            hi = mid
    return lo


robust = {}
for name in ["PP", "PP+Obs", "LQR", "LQR+Obs"]:
    a_max = bisect(lambda a: survives(name, init_angle=a), 0.02, 1.2)
    f_max = bisect(lambda f: survives(name, init_angle=0.0, push=f), 0.5, 120.0)
    mass_ok = {str(s): survives(name, init_angle=0.08, mass_scale=s) for s in (0.5, 0.75, 1.25, 1.5, 2.0)}
    robust[name] = dict(max_init_angle_deg=math.degrees(a_max), max_push_N=f_max, mass_ok=mass_ok)
    print(name, robust[name])
metrics["robustness"] = robust

# ----------------------------------------------------------------------------
# 12. Q/R trade-off sweep for LQR (R variation)
# ----------------------------------------------------------------------------
sweep = []
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.7))
cmap = plt.get_cmap("viridis")
Rs = [1.0, 5.0, 25.0, 100.0]
for i, Rv in enumerate(Rs):
    _, Kr = care(Aa, Ba, Q_LQR, Rv)
    ctrl = StateFeedbackController(Kr[:4], Kr[4], x_ref=X_REF, ref_step_time=T_STEP)
    T, X, _, U, fallen = simulate(ctrl, duration=9.0, init_angle=0.08)
    col = cmap(i / (len(Rs) - 1) * 0.9)
    axs[0].plot(T, X[:, 0], color=col, lw=1.6, label=f"R = {Rv:g}")
    axs[1].plot(T, U, color=col, lw=1.4)
    sm = step_metrics(T, X, U, X_REF, T_STEP, 9.0)
    sweep.append(dict(R=Rv, K=Kr.tolist(), poles=[complex(v) for v in np.linalg.eigvals(Aa - np.outer(Ba, Kr))],
                      **sm, init_peak_tau=float(np.max(np.abs(U[T < T_STEP])))))
axs[0].set_xlabel("Time (s)")
axs[0].set_ylabel(r"$x$ (m)")
axs[0].legend(fontsize=7.5)
axs[0].grid(alpha=0.3)
axs[1].set_xlabel("Time (s)")
axs[1].set_ylabel(r"$\tau$ (N·m)")
axs[1].set_xlim(0.0, 0.5)
axs[1].set_ylim(-0.3, 1.8)
axs[1].set_title("(b) Initial balancing torque (0–0.5 s)")
axs[0].set_title("(a) Position step response")
axs[1].grid(alpha=0.3)
plt.tight_layout()
plt.savefig(FIG / "fig_lqr_sweep.png", dpi=220)
plt.close(fig)
metrics["lqr_sweep"] = sweep

# ----------------------------------------------------------------------------
# 13. MuJoCo 3D snapshots (offscreen rendering)
# ----------------------------------------------------------------------------
try:
    model = mujoco.MjModel.from_xml_path(str(MODEL_PATH))
    data = mujoco.MjData(model)
    renderer = mujoco.Renderer(model, height=480, width=640)
    cam = mujoco.MjvCamera()
    cam.distance, cam.azimuth, cam.elevation = 1.35, 120, -15
    cam.lookat[:] = [0.0, 0.0, 0.18]
    # (a) static model
    set_initial_pitch(data, 0.0)
    mujoco.mj_forward(model, data)
    renderer.update_scene(data, camera=cam)
    img_a = renderer.render().copy()
    # (b) snapshots of LQR + observer during step
    ctrl = make_controllers(X_REF, 0.3)["PP+Obs"]
    set_initial_pitch(data, 0.08)
    mujoco.mj_forward(model, data)
    ctrl.reset()
    shots = {}
    targets = [0.0, 0.55, 1.2, 4.0]
    dt = model.opt.timestep
    cid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "chassis")
    for i in range(int(4.05 / dt)):
        st, sen = read_state_and_sensors(model, data)
        for tg in targets:
            if tg not in shots and data.time >= tg:
                c2 = mujoco.MjvCamera()
                c2.distance, c2.azimuth, c2.elevation = 1.5, 90, -8
                c2.lookat[:] = [0.25, 0.0, 0.18]
                renderer.update_scene(data, camera=c2)
                shots[tg] = renderer.render().copy()
        tau = ctrl.compute_torque(data.time, st, sen, dt)
        data.ctrl[:] = float(np.clip(0.5 * tau, -3, 3))
        mujoco.mj_step(model, data)
    plt.imsave(FIG / "fig_mujoco_model.png", img_a)
    fig, axs = plt.subplots(1, 4, figsize=(7.2, 2.0))
    for a_, tg in zip(axs, targets):
        a_.imshow(shots[tg])
        a_.set_title(f"t = {tg:.2f} s", fontsize=9)
        a_.axis("off")
    plt.tight_layout()
    plt.savefig(FIG / "fig_mujoco_snapshots.png", dpi=220)
    plt.close(fig)
    metrics["render_ok"] = True
except Exception as exc:  # pragma: no cover
    print("[WARN] offscreen rendering failed:", exc)
    metrics["render_ok"] = False


def _ser(o):
    if isinstance(o, complex):
        return [o.real, o.imag]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.integer):
        return int(o)
    raise TypeError(type(o))


with open(FIG / "metrics.json", "w") as fh:
    json.dump(metrics, fh, indent=2, default=_ser)
print(json.dumps({k: v for k, v in metrics.items() if k not in ("A", "B")}, indent=1, default=_ser))
