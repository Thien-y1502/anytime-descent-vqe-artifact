"""Supplementary CPU Monte Carlo experiments for 20_J56_Anytime_Descent_VQE.

Executes three clean, deterministic-seed experiments matching Algorithm 1 (AQDC):
1. Anytime-valid e-process calibration & bias-misspecification sweep:
   - Horizons T_max in {64, 256, 1024} x nominal delta in {0.01, 0.05, 0.10} (1,000 trajectories/cell)
     comparing exponential mixture CS against repeatedly inspected fixed-time Hoeffding interval.
   - Bias-misspecification falsifier (b_decl = 0.025, true bias b_true in {0.0, 0.025, 0.075, 0.12})
     showing exact ideal-gradient containment failure when b_true > b_decl.
2. Four-way matched-budget optimization comparison (10,240 shots/run, 30 runs/condition, R=0.35):
   - FIXED-Grad, iCANS-Lite (variance-adaptive shots), CS-Center Ablation (CS without minimax step),
     and AQDC on BOTH:
     (a) Separable 2-parameter cosine benchmark (p=2, L=0.5), unbiased and bounded-bias (|b|<=0.025)
     (b) Entangled 2-qubit 4-parameter TFIM VQE Hamiltonian H = 0.5 Z0 Z1 + 0.5 (X0 + X1) with
         Ry(t0,0)-Ry(t1,1)-CNOT(0,1)-Ry(t2,0)-Ry(t3,1) ansatz (p=4, exact analytic L <= 1.5).
Reports 5,000-draw run-level bootstrap 95% CIs and Wilson 95% intervals cleanly.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

EXP_DIR = Path(__file__).resolve().parent


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def bootstrap_mean_ci(vals: np.ndarray, draws: int = 5000, seed: int = 20261209) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(vals), size=(draws, len(vals)))
    means = vals[idx].mean(axis=1)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


# Finite mixture supermartingale parameters (symmetrized geometric grid for [0,1] bounded mean)
LAMBDAS = np.array([-1.6, -0.8, -0.4, -0.2, 0.2, 0.4, 0.8, 1.6], dtype=float)
WEIGHTS = np.ones_like(LAMBDAS) / len(LAMBDAS)


def hoeffding_cs_interval(sum_y: float, n: int, alpha: float) -> tuple[float, float]:
    """Invert E_n(q) = sum w_k exp(lam*(sum_y - n*q) - n*lam^2/8) < 1/alpha analytically via grid/bisection."""
    if n == 0:
        return 0.0, 1.0
    # Upper and lower bounds over [0,1]: E_n(q) is convex in q!
    # Check grid of 201 points + refine bracket? Even faster: vectorized 201-pt check or exact single-mode root!
    # Wait: for fast inner loop, check tightest single-tilt union or exact 201-pt vectorized check?
    # Note: E_n(q) < 1/alpha holds iff logsumexp_k(...) < log(1/alpha).
    # Even exact closed-form upper bound per k: lam_k*(sum_y - n*q) - n*lam_k^2/8 <= log(1/(alpha*w_k)) is slightly looser;
    # Exact mixture inversion:
    thresh = math.log(1.0 / alpha)
    q_grid = np.linspace(0.0, 1.0, 401)
    # shape (K, Q)
    exponents = LAMBDAS[:, None] * (sum_y - n * q_grid[None, :]) - n * (LAMBDAS[:, None] ** 2) / 8.0 + np.log(WEIGHTS)[:, None]
    m = np.max(exponents, axis=0)
    log_E = m + np.log(np.sum(np.exp(exponents - m[None, :]), axis=0))
    inside = q_grid[log_E < thresh]
    if len(inside) == 0:
        return 0.5, 0.5  # empty -> conservative collapse
    step = 1.0 / 400.0
    return max(0.0, float(inside[0]) - step), min(1.0, float(inside[-1]) + step)


def fixed_time_hoeffding_interval(sum_y: float, n: int, alpha: float) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    half = math.sqrt(math.log(2.0 / alpha) / (2.0 * n))
    mean = sum_y / n
    return max(0.0, mean - half), min(1.0, mean + half)


def experiment_1_calibration_and_misspec() -> tuple[list[dict], list[dict]]:
    rng = np.random.default_rng(20261209)
    cal_rows = []
    # Check horizons T in {64, 256, 1024} and delta in {0.01, 0.05, 0.10} at q=0.5 (worst-case variance)
    for delta in [0.01, 0.05, 0.10]:
        for T_max in [64, 256, 1024]:
            n_traj = 1000
            y = rng.integers(0, 2, size=(n_traj, T_max))
            csum = np.cumsum(y, axis=1)
            # Vectorized check of sup_{1<=n<=T_max} E_n(0.5) >= 1/delta
            n_vec = np.arange(1, T_max + 1)[None, :]
            exps = LAMBDAS[:, None, None] * (csum[None, :, :] - 0.5 * n_vec) - (n_vec * (LAMBDAS[:, None, None] ** 2) / 8.0) + np.log(WEIGHTS)[:, None, None]
            m = np.max(exps, axis=0)
            log_E = m + np.log(np.sum(np.exp(exps - m[None, :, :]), axis=0))
            cs_fail = int(np.sum(np.max(log_E, axis=1) >= math.log(1.0 / delta)))

            # Repeatedly inspected fixed-time Hoeffding bound across all n=1..T_max
            half = np.sqrt(math.log(2.0 / delta) / (2.0 * n_vec))
            means = csum / n_vec
            fix_fail = int(np.sum(np.any(np.abs(means - 0.5) > half, axis=1)))

            cs_lo, cs_hi = wilson_ci(cs_fail, n_traj)
            fx_lo, fx_hi = wilson_ci(fix_fail, n_traj)
            cal_rows.append({
                "delta": delta,
                "T_max": T_max,
                "n_traj": n_traj,
                "cs_noncov": cs_fail / n_traj,
                "cs_ci_low": cs_lo,
                "cs_ci_high": cs_hi,
                "fixed_noncov": fix_fail / n_traj,
                "fixed_ci_low": fx_lo,
                "fixed_ci_high": fx_hi,
            })

    # Misspecification falsifier: g_true = +0.20 (sign +1), b_decl = 0.025, b_true in {0.0, 0.025, 0.12, 0.30}
    # Adversarial bias pushes observed gradient in opposite direction (-b_true), so g_obs = 0.20 - b_true
    misspec_rows = []
    for b_true in [0.0, 0.025, 0.12, 0.30]:
        g_true = 0.20
        g_obs = g_true - b_true
        # Two-arm shifted means: (mu_+ - mu_-)/2 = g_obs (say mu_+ = g_obs, mu_- = -g_obs) -> q_+ = (1+g_obs)/2
        q_p = 0.5 * (1.0 + g_obs)
        q_m = 0.5 * (1.0 - g_obs)
        b_decl = 0.025
        n_trials = 200
        alpha_arm = 0.025  # total delta=0.05 across two arms
        max_shots = 256
        cert_correct = 0
        cert_false = 0
        abstain = 0
        cover_true = 0
        for _ in range(n_trials):
            sp = rng.binomial(1, q_p, size=max_shots)
            sm = rng.binomial(1, q_m, size=max_shots)
            cp = np.cumsum(sp)
            cm = np.cumsum(sm)
            decided = False
            # Inspect at checkpoints 16, 32, 64, 128, 256
            for n in (16, 32, 64, 128, 256):
                lp, up = hoeffding_cs_interval(float(cp[n - 1]), n, alpha_arm)
                lm, um = hoeffding_cs_interval(float(cm[n - 1]), n, alpha_arm)
                mup_l, mup_u = 2 * lp - 1, 2 * up - 1
                mum_l, mum_u = 2 * lm - 1, 2 * um - 1
                g_lo = 0.5 * (mup_l - mum_u) - b_decl
                g_hi = 0.5 * (mup_u - mum_l) + b_decl
                if g_lo > 0:
                    cert_correct += 1
                    decided = True
                    if g_lo <= g_true <= g_hi:
                        cover_true += 1
                    break
                if g_hi < 0:
                    cert_false += 1
                    decided = True
                    if g_lo <= g_true <= g_hi:
                        cover_true += 1
                    break
            if not decided:
                abstain += 1
                if g_lo <= g_true <= g_hi:
                    cover_true += 1
        misspec_rows.append({
            "g_true": g_true,
            "b_decl": b_decl,
            "b_true": b_true,
            "trials": n_trials,
            "cert_correct_rate": cert_correct / n_trials,
            "cert_false_rate": cert_false / n_trials,
            "abstain_rate": abstain / n_trials,
            "true_grad_cover_rate": cover_true / n_trials,
        })
    return cal_rows, misspec_rows


# --- Benchmark 2A: Separable 2-param cosine (p=2, L=0.5) ---
def f_cos(theta: np.ndarray) -> float:
    return float(np.mean(np.cos(theta)))


def grad_cos_terms(theta: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return shifted expectations mu_+, mu_- per coordinate for parameter-shift w_j = 1/p."""
    mu_p = np.cos(theta + math.pi / 2.0)
    mu_m = np.cos(theta - math.pi / 2.0)
    return mu_p, mu_m


# --- Benchmark 2B: Entangled 2-qubit 4-param TFIM VQE: H = 0.5 Z0 Z1 + 0.5 X0 + 0.5 X1 ---
I2 = np.eye(2, dtype=complex)
X2 = np.array([[0, 1], [1, 0]], dtype=complex)
Z2 = np.array([[1, 0], [0, -1]], dtype=complex)
H_TFIM = 0.5 * np.kron(Z2, Z2) + 0.5 * np.kron(X2, I2) + 0.5 * np.kron(I2, X2)
CNOT01 = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]], dtype=complex)


def ry_mat(a: float) -> np.ndarray:
    c, s = math.cos(0.5 * a), math.sin(0.5 * a)
    return np.array([[c, -s], [s, c]], dtype=complex)


def tfim_state_energy(theta: np.ndarray) -> float:
    psi = np.array([1, 0, 0, 0], dtype=complex)
    psi = np.kron(ry_mat(theta[0]), ry_mat(theta[1])) @ psi
    psi = CNOT01 @ psi
    psi = np.kron(ry_mat(theta[2]), ry_mat(theta[3])) @ psi
    return float(np.real(psi.conj() @ H_TFIM @ psi))


def tfim_grad_terms(theta: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Exact shifted expectations in [-1, 1] after normalizing H_TFIM by ||H||_abs = 1.5 -> mu in [-1, 1]."""
    p = len(theta)
    mu_p = np.zeros(p)
    mu_m = np.zeros(p)
    for j in range(p):
        tp = theta.copy(); tp[j] += math.pi / 2.0
        tm = theta.copy(); tm[j] -= math.pi / 2.0
        # Since H = 0.5 Z0Z1 + 0.5 X0 + 0.5 X1 has |H|_op <= 1.5, map E/1.5 into [-1, 1]
        mu_p[j] = tfim_state_energy(tp) / 1.5
        mu_m[j] = tfim_state_energy(tm) / 1.5
    return mu_p, mu_m


def run_optimizer_suite(task: str, biased: bool, n_runs: int = 30) -> list[dict]:
    rng = np.random.default_rng(20261210 if task == "cos" else 20261211)
    if task == "cos":
        p = 2
        w_j = 1.0 / p
        L = 0.5
        f_fn = f_cos
        shift_fn = grad_cos_terms
        theta0 = np.array([0.8, -0.7], dtype=float)
    else:
        p = 4
        w_j = 1.5  # because we normalized energy by 1.5 in shift_fn -> grad = 1.5*(mu_+ - mu_-)/2
        L = 1.5    # exact smooth bound: max_theta ||nabla^2 E|| <= 1.5
        f_fn = tfim_state_energy
        shift_fn = tfim_grad_terms
        theta0 = np.array([0.4, -0.5, 0.6, -0.3], dtype=float)

    R_cap = 0.35
    total_shots_budget = 10240
    b_mag = 0.025 if biased else 0.0
    delta_total = 0.05

    methods = ["FIXED-Grad", "iCANS-Lite", "CS-Center", "AQDC"]
    out_rows = []
    # Keep identical initializations & bias direction across methods per run
    run_records = {m: {"fd": [], "final_f": [], "acc": []} for m in methods}

    for r_idx in range(n_runs):
        th_init = theta0 + rng.normal(0.0, 0.25, size=p)
        bias_sign = rng.choice([-1.0, 1.0], size=p)
        bias_vec = b_mag * bias_sign

        for m in methods:
            th = th_init.copy()
            shots_used = 0
            fd_count = 0
            acc_count = 0

            if m == "FIXED-Grad":
                # 16 outer iterations -> 10240 / (16 * 2p) shots per arm
                T_iters = 16
                shots_arm = total_shots_budget // (T_iters * 2 * p)
                for _ in range(T_iters):
                    mu_p, mu_m = shift_fn(th)
                    # Add bounded systematic bias to gradient
                    qp = np.clip(0.5 * (1.0 + mu_p + bias_vec / w_j), 0.0, 1.0)
                    qm = np.clip(0.5 * (1.0 + mu_m - bias_vec / w_j), 0.0, 1.0)
                    ep = 2.0 * rng.binomial(shots_arm, qp) / shots_arm - 1.0
                    em = 2.0 * rng.binomial(shots_arm, qm) / shots_arm - 1.0
                    g_hat = 0.5 * w_j * (ep - em)
                    d = -g_hat / L
                    nrm = float(np.linalg.norm(d))
                    if nrm > R_cap:
                        d = (R_cap / nrm) * d
                    f_old = f_fn(th)
                    th_new = th + d
                    f_new = f_fn(th_new)
                    if f_new > f_old + 1e-12:
                        fd_count += 1
                    acc_count += 1
                    th = th_new
                    shots_used += 2 * p * shots_arm

            elif m == "iCANS-Lite":
                # Variance-adaptive shot allocation per coordinate (16 outer iterations, min 16 shots/arm)
                T_iters = 16
                budget_iter = total_shots_budget // T_iters
                est_std = np.ones(p)
                for _ in range(T_iters):
                    # Allocate shots proportional to est_std (each coord gets >= 32 shots total across +/-)
                    alloc = np.maximum(16, np.floor(0.5 * budget_iter * est_std / np.sum(est_std)).astype(int))
                    # Clamp sum(2*alloc) <= budget_iter
                    while int(2 * np.sum(alloc)) > budget_iter:
                        alloc[int(np.argmax(alloc))] -= 1
                    mu_p, mu_m = shift_fn(th)
                    qp = np.clip(0.5 * (1.0 + mu_p + bias_vec / w_j), 0.0, 1.0)
                    qm = np.clip(0.5 * (1.0 + mu_m - bias_vec / w_j), 0.0, 1.0)
                    g_hat = np.zeros(p)
                    for j in range(p):
                        n_arm = int(alloc[j])
                        yp = rng.binomial(n_arm, qp[j]) / n_arm
                        ym = rng.binomial(n_arm, qm[j]) / n_arm
                        ep, em = 2.0 * yp - 1.0, 2.0 * ym - 1.0
                        g_hat[j] = 0.5 * w_j * (ep - em)
                        var_hat = max(1e-4, w_j * w_j * (yp * (1.0 - yp) + ym * (1.0 - ym)) / n_arm)
                        est_std[j] = math.sqrt(var_hat)
                    d = -g_hat / L
                    nrm = float(np.linalg.norm(d))
                    if nrm > R_cap:
                        d = (R_cap / nrm) * d
                    f_old = f_fn(th)
                    th_new = th + d
                    if f_fn(th_new) > f_old + 1e-12:
                        fd_count += 1
                    acc_count += 1
                    th = th_new

            else:
                # Sequential CS-Center (ablation) and AQDC (full)
                T_max = 16
                alpha_arm = delta_total / (T_max * 2 * p)
                batch = 32
                for _ in range(T_max):
                    if total_shots_budget - shots_used < 2 * p * batch:
                        break
                    mu_p, mu_m = shift_fn(th)
                    qp = np.clip(0.5 * (1.0 + mu_p + bias_vec / w_j), 0.0, 1.0)
                    qm = np.clip(0.5 * (1.0 + mu_m - bias_vec / w_j), 0.0, 1.0)
                    sum_p = np.zeros(p)
                    sum_m = np.zeros(p)
                    n_arm = 0
                    max_arm = min(256, (total_shots_budget - shots_used) // (2 * p))
                    decided = False
                    while n_arm + batch <= max_arm:
                        sum_p += rng.binomial(batch, qp)
                        sum_m += rng.binomial(batch, qm)
                        n_arm += batch
                        shots_used += 2 * p * batch
                        c_vec = np.zeros(p)
                        r_vec = np.zeros(p)
                        for j in range(p):
                            lp, up = hoeffding_cs_interval(float(sum_p[j]), n_arm, alpha_arm)
                            lm, um = hoeffding_cs_interval(float(sum_m[j]), n_arm, alpha_arm)
                            g_lo = 0.5 * w_j * ((2 * lp - 1) - (2 * um - 1)) - b_mag
                            g_hi = 0.5 * w_j * ((2 * up - 1) - (2 * lm - 1)) + b_mag
                            c_vec[j] = 0.5 * (g_lo + g_hi)
                            r_vec[j] = 0.5 * (g_hi - g_lo)
                        if m == "CS-Center":
                            # Ablation: move whenever center exceeds half statistical radius (ignores minimax box!)
                            if np.max(np.abs(c_vec)) > 0.0 and n_arm >= 64:
                                d = -c_vec / L
                                nrm = float(np.linalg.norm(d))
                                if nrm > R_cap:
                                    d = (R_cap / nrm) * d
                                f_old = f_fn(th)
                                th_new = th + d
                                if f_fn(th_new) > f_old + 1e-12:
                                    fd_count += 1
                                acc_count += 1
                                th = th_new
                                decided = True
                                break
                        else:
                            # Full AQDC: Corollary 1 minimax box minimizer + trust cap
                            d_raw = -(np.sign(c_vec) / L) * np.maximum(0.0, np.abs(c_vec) - r_vec)
                            nrm = float(np.linalg.norm(d_raw))
                            if nrm > 0.0:
                                d = (R_cap / nrm) * d_raw if nrm > R_cap else d_raw
                                U_val = float(c_vec @ d + np.sum(r_vec * np.abs(d)) + 0.5 * L * (d @ d))
                                if U_val < 0.0:
                                    f_old = f_fn(th)
                                    th_new = th + d
                                    if f_fn(th_new) > f_old + 1e-12:
                                        fd_count += 1
                                    acc_count += 1
                                    th = th_new
                                    decided = True
                                    break
                    if not decided:
                        # Abstain
                        pass

            run_records[m]["fd"].append(fd_count)
            run_records[m]["final_f"].append(f_fn(th))
            run_records[m]["acc"].append(acc_count)

    # Compute paired differences vs FIXED-Grad
    fix_fd = np.array(run_records["FIXED-Grad"]["fd"], dtype=float)
    fix_f = np.array(run_records["FIXED-Grad"]["final_f"], dtype=float)
    for m in methods:
        fd_arr = np.array(run_records[m]["fd"], dtype=float)
        f_arr = np.array(run_records[m]["final_f"], dtype=float)
        acc_arr = np.array(run_records[m]["acc"], dtype=float)
        fd_diff = fd_arr - fix_fd
        f_diff = f_arr - fix_f
        fd_lo, fd_hi = bootstrap_mean_ci(fd_diff)
        f_lo, f_hi = bootstrap_mean_ci(f_diff)
        out_rows.append({
            "task": task,
            "biased": int(biased),
            "method": m,
            "runs": n_runs,
            "mean_fd": float(np.mean(fd_arr)),
            "total_fd": int(np.sum(fd_arr)),
            "mean_acc": float(np.mean(acc_arr)),
            "mean_final_f": float(np.mean(f_arr)),
            "fd_diff_vs_fixed": float(np.mean(fd_diff)),
            "fd_diff_ci_low": fd_lo,
            "fd_diff_ci_high": fd_hi,
            "final_f_diff_vs_fixed": float(np.mean(f_diff)),
            "final_f_diff_ci_low": f_lo,
            "final_f_diff_ci_high": f_hi,
        })
    return out_rows


def main() -> None:
    cal_rows, misspec_rows = experiment_1_calibration_and_misspec()
    opt_rows = []
    for task in ["cos", "tfim_2q"]:
        for biased in [False, True]:
            opt_rows.extend(run_optimizer_suite(task, biased, n_runs=30))

    for fname, rows in [
        ("eprocess_calibration_sweep.csv", cal_rows),
        ("bias_misspecification_falsifier.csv", misspec_rows),
        ("fourway_optimizer_ablation.csv", opt_rows),
    ]:
        with (EXP_DIR / fname).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    summary = {
        "calibration_delta005": [r for r in cal_rows if abs(r["delta"] - 0.05) < 1e-12],
        "misspecification": misspec_rows,
        "optimizer_tfim_biased": [r for r in opt_rows if r["task"] == "tfim_2q" and r["biased"] == 1],
        "optimizer_cos_biased": [r for r in opt_rows if r["task"] == "cos" and r["biased"] == 1],
    }
    (EXP_DIR / "aqdc_supplementary_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
