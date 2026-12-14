"""
Controller & Observer Implementations for EEE 4525 Self-Balancing Robot Project.

Contains the MATLAB-computed gains from matlab/controller_design_template.m
for real-time verification in the independent 3D MuJoCo physics simulator:
  - PassiveController (open-loop test)
  - StateFeedbackController (Step 5 Pole Placement or Step 8 LQR + Integral)
  - ObserverIntegralController (Step 6 Full-Order Luenberger Observer + Integral)
"""

import numpy as np


# Linearized model matrices (A, B, C) matching matlab/controller_design_template.m
def get_linear_model():
    Mb = 2.0
    l = 0.18
    Ib = 0.016067
    mw = 0.25
    Mw = 2.0 * mw
    Rw = 0.05
    Iw = 0.0003125
    g = 9.81

    M_eff = Mb + Mw + (2.0 * Iw) / (Rw**2)
    J_eff = Ib + Mb * l**2
    Delta = M_eff * J_eff - (Mb * l) ** 2

    a23 = -((Mb * l) ** 2) * g / Delta
    a43 = (M_eff * Mb * g * l) / Delta
    b2 = (J_eff / Rw + Mb * l) / Delta
    b4 = -(Mb * l / Rw + M_eff) / Delta

    A = np.array([
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, a23, 0.0],
        [0.0, 0.0, 0.0, 1.0],
        [0.0, 0.0, a43, 0.0],
    ])
    B = np.array([0.0, b2, 0.0, b4])
    C = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
    ])
    return A, B, C


# Gains computed in MATLAB (update these whenever you re-tune in MATLAB!)
K_PP = np.array([-3.9608, -1.6657, -4.0147, -0.5642])
KI_PP = 5.0521

K_LQR = np.array([-1.2052, -1.1769, -5.2850, -0.9379])
KI_LQR = 0.4472

L_OBS = np.array([
    [32.9199,   1.0424],
    [270.2251,  3.5319],
    [0.9514,   33.0801],
    [15.6733, 377.4448],
])

# Loop Transfer Recovery (LTR) observer gain (Q_o = 100*B*B' + 1e-2*I, R_o = 1e-4*I)
L_LTR = np.array([
    [28.622,   -87.304],
    [4170.6,  -20913.0],
    [-87.304,   450.60],
    [-20925.0, 105280.0],
])


class BaseController:
    """Base interface for all controllers tested in the MuJoCo simulator."""

    def reset(self):
        pass

    def compute_torque(self, t: float, state: np.ndarray, sensors: dict, dt: float) -> float:
        raise NotImplementedError


class PassiveController(BaseController):
    """Zero-torque controller (open-loop test: robot falls over)."""

    def compute_torque(self, t: float, state: np.ndarray, sensors: dict, dt: float) -> float:
        return 0.0


class StateFeedbackController(BaseController):
    """
    Full-state feedback + Integral action (Steps 5 & 8):
        x_i_dot = x_ref - x
        u = -K * x - Ki * x_i
    """

    def __init__(self, K, Ki: float = 0.0, x_ref: float = 0.0, ref_step_time: float = 1.5):
        self.K = np.asarray(K, dtype=float)
        self.Ki = float(Ki)
        self.x_ref = float(x_ref)
        self.ref_step_time = float(ref_step_time)
        self.int_error = 0.0

    def reset(self):
        self.int_error = 0.0

    def compute_torque(self, t: float, state: np.ndarray, sensors: dict, dt: float) -> float:
        r = self.x_ref if t >= self.ref_step_time else 0.0
        self.int_error += (r - state[0]) * dt
        u = -float(np.dot(self.K, state)) - self.Ki * self.int_error
        return u


class ObserverIntegralController(BaseController):
    """
    Step 6 Full-Order Luenberger Observer + State Feedback + Integral Action:
        Uses ONLY sensor measurements y = [x_encoder, theta_imu].
        x_hat_dot = A * x_hat + B * u_applied + L * (y - C * x_hat)
        x_i_dot   = x_ref - x_meas
        u         = -K * x_hat - Ki * x_i
    """

    def __init__(self, K, Ki: float, L, x_ref: float = 0.0, ref_step_time: float = 1.5):
        self.A, self.B, self.C = get_linear_model()
        self.K = np.asarray(K, dtype=float).reshape(-1)
        self.Ki = float(Ki)
        self.L = np.asarray(L, dtype=float)
        self.x_ref = float(x_ref)
        self.ref_step_time = float(ref_step_time)
        self.x_hat = np.zeros(4)
        self.int_error = 0.0

    def reset(self):
        self.x_hat = np.zeros(4)
        self.int_error = 0.0

    def compute_torque(self, t: float, state: np.ndarray, sensors: dict, dt: float) -> float:
        R_w = 0.05
        theta_meas = sensors["pitch_angle"]
        # Wheel encoder measures rotation relative to chassis -> add theta for world wheel angle
        x_meas = R_w * (sensors["wheel_angle"] + theta_meas)
        y = np.array([x_meas, theta_meas])

        r = self.x_ref if t >= self.ref_step_time else 0.0
        self.int_error += (r - x_meas) * dt

        u = -float(np.dot(self.K, self.x_hat)) - self.Ki * self.int_error
        u_sat = float(np.clip(u, -6.0, 6.0))

        # RK2 (midpoint) integration for observer stability
        def obs_rhs(xh):
            return self.A @ xh + self.B * u_sat + self.L @ (y - self.C @ xh)

        k1 = obs_rhs(self.x_hat)
        k2 = obs_rhs(self.x_hat + 0.5 * dt * k1)
        self.x_hat = self.x_hat + dt * k2
        return u
