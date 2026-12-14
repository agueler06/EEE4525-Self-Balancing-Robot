%% EEE 4525 Control System Design — Two-Wheeled Self-Balancing Robot
% MATLAB Design Template (Steps 3, 4, 5, 6, 7, 8)
%
% Instructions:
% 1. Fill in the TODO lines with your own chosen design specifications
%    (Ts, Mp, extra poles, observer poles, Q, R).
% 2. Click "Run" in MATLAB to compute your own controller & observer gains.
% 3. Copy your resulting gains (K, Ki, L) into simulator/controller_template.py
%    to verify them in real time on the 3D MuJoCo simulator (Step 9).

clear; clc; close all;

%% ========================================================================
%  STEP 3: Physical Parameters & Linearized State-Space Model (A, B, C, D)
%  (Matches simulator/self_balancing_robot.xml exactly)
%  ========================================================================
Mb = 2.0;          % Chassis mass (kg)
l  = 0.18;         % Chassis CoM height above wheel axle (m)
Ib = 0.016067;     % Chassis pitch inertia about CoM (kg*m^2)
mw = 0.25;         % Single wheel mass (kg)
Mw = 2 * mw;       % Total wheel mass (kg)
Rw = 0.05;         % Wheel radius (m)
Iw = 0.0003125;    % Single wheel rotational inertia about axle (kg*m^2)
g  = 9.81;         % Gravity (m/s^2)

% Effective mass & inertia terms from Euler-Lagrange equations
M_eff = Mb + Mw + (2 * Iw) / (Rw^2);
J_eff = Ib + Mb * l^2;
Delta = M_eff * J_eff - (Mb * l)^2;

% Linearized state-space matrices around upright equilibrium (theta = 0)
% State vector: x = [position; velocity; pitch_angle; pitch_rate]
a23 = -(Mb * l)^2 * g / Delta;
a43 =  (M_eff * Mb * g * l) / Delta;
b2  =  (J_eff / Rw + Mb * l) / Delta;
b4  = -(Mb * l / Rw + M_eff) / Delta;

A = [ 0,   1,   0,   0;
      0,   0, a23,   0;
      0,   0,   0,   1;
      0,   0, a43,   0 ];

B = [ 0; b2; 0; b4 ];

% Sensors: wheel encoder (x) + IMU pitch angle (theta)
C = [ 1, 0, 0, 0;
      0, 0, 1, 0 ];
D = [ 0; 0 ];

fprintf('=== STEP 3: Open-Loop Eigenvalues ===\n');
disp(eig(A));

%% ========================================================================
%  STEP 4: Controllability and Observability Tests
%  ========================================================================
Co = ctrb(A, B);
Ob = obsv(A, C);

fprintf('=== STEP 4: Controllability & Observability ===\n');
fprintf('Rank(Controllability) = %d (need 4)\n', rank(Co));
fprintf('Rank(Observability)   = %d (need 4)\n\n', rank(Ob));

%% ========================================================================
%  STEP 5: State Feedback (Pole Placement) + Integral Action
%  ========================================================================
% Augmented system for position reference tracking: x_i_dot = x_ref - x
Cr = [1, 0, 0, 0];
Aa = [A, zeros(4,1); -Cr, 0];
Ba = [B; 0];
fprintf('Rank(Augmented Controllability) = %d (need 5)\n', rank(ctrb(Aa, Ba)));

% TODO (Step 5): Choose your own time-domain specifications!
Ts = 2.0;    % <-- EDIT: desired settling time (seconds), e.g., 1.5 to 3.0
Mp = 10;     % <-- EDIT: desired percent overshoot (%), e.g., 5 to 15

zeta = -log(Mp/100) / sqrt(pi^2 + (log(Mp/100))^2);
wn   = 4 / (zeta * Ts);

p1 = -zeta*wn + 1j*wn*sqrt(1 - zeta^2);
p2 = -zeta*wn - 1j*wn*sqrt(1 - zeta^2);

% TODO (Step 5): Choose 3 distinct non-dominant poles farther left than real(p1)
p3 = -6.0;   % <-- EDIT
p4 = -7.0;   % <-- EDIT
p5 = -8.0;   % <-- EDIT

p_desired = [p1, p2, p3, p4, p5];
Ka_pp = place(Aa, Ba, p_desired);
K_pp  = Ka_pp(1:4);
Ki_pp = Ka_pp(5);

fprintf('\n=== STEP 5: Pole Placement + Integral Gains ===\n');
disp('K_pp  ='); disp(K_pp);
disp('Ki_pp ='); disp(Ki_pp);
disp('Closed-loop poles (Pole Placement):'); disp(eig(Aa - Ba*Ka_pp));

%% ========================================================================
%  STEP 6: Full-Order Luenberger Observer Design
%  ========================================================================
% TODO (Step 6): Choose 4 distinct observer poles (typically 3x-5x faster than controller)
p_obs = [-15, -16, -17, -18];  % <-- EDIT

% Duality: observer poles are eigenvalues of (A - L*C) = (A' - C'*L')'
L = place(A', C', p_obs)';

% Loop Transfer Recovery (LTR) observer to recover full-state robustness under unmodeled damping
Qo_ltr = 100 * (B * B') + 1e-2 * eye(4);
Ro_ltr = 1e-4 * eye(2);
L_ltr = lqr(A', C', Qo_ltr, Ro_ltr)';

fprintf('\n=== STEP 6: Full-Order Observer Gain L (4x2) ===\n');
disp(L);
disp('Observer error eigenvalues:'); disp(eig(A - L*C));
fprintf('LTR Observer Gain L_ltr (4x2):\n');
disp(L_ltr);
disp('LTR Observer eigenvalues:'); disp(eig(A - L_ltr*C));

%% ========================================================================
%  STEP 7 (Optional): Lyapunov Stability Analysis
%  ========================================================================
Acl_pp = Aa - Ba * Ka_pp;
Q_lyap = eye(5);
P_lyap = lyap(Acl_pp', Q_lyap);  % Solves Acl'*P + P*Acl = -Q_lyap

fprintf('\n=== STEP 7: Lyapunov Matrix P Eigenvalues (all > 0 => stable) ===\n');
disp(eig(P_lyap));

%% ========================================================================
%  STEP 8: LQR Controller Design (+ Integral Action) & Comparison
%  ========================================================================
% TODO (Step 8): Tune your own Q (5x5) and R (scalar) weights!
% State order: [x, x_dot, theta, theta_dot, x_int]
Q_lqr = diag([10, 1, 100, 10, 5]);   % <-- EDIT & TUNE
R_lqr = 25.0;                         % <-- EDIT & TUNE

[Ka_lqr, ~, eig_lqr] = lqr(Aa, Ba, Q_lqr, R_lqr);
K_lqr  = Ka_lqr(1:4);
Ki_lqr = Ka_lqr(5);

fprintf('\n=== STEP 8: LQR + Integral Gains ===\n');
disp('K_lqr  ='); disp(K_lqr);
disp('Ki_lqr ='); disp(Ki_lqr);
disp('Closed-loop poles (LQR):'); disp(eig_lqr);
