"""Enzymatic assay kinetics (Michaelis-Menten, Cheng-Prusoff), dynamic N×M plate simulator, and raw OD QC fitter."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
from scipy.optimize import curve_fit

from app.models import AssayProtocol
from app.schemas import AssayProtocolOut
from app.services.chemistry import ic50_nm_to_pic50, pic50_to_ic50_nm


def compute_cheng_prusoff_factor(
    substrate_conc_um: Optional[float],
    km_um: Optional[float],
) -> float:
    """Compute competitive inhibition Cheng-Prusoff factor (1 + [S]/Km).

    Returns 1.0 when substrate concentration or Km is unspecified.
    """
    if substrate_conc_um is None or km_um is None:
        return 1.0
    if substrate_conc_um <= 0 or km_um <= 0:
        return 1.0
    return float(1.0 + (substrate_conc_um / km_um))


def serialize_assay_protocol(proto: AssayProtocol) -> AssayProtocolOut:
    """Serialize an ORM AssayProtocol into its API schema with Cheng-Prusoff factor."""
    cp = compute_cheng_prusoff_factor(proto.substrate_conc_um, proto.km_um)
    return AssayProtocolOut(
        id=proto.id,
        target_id=proto.target_id,
        protocol_name=proto.protocol_name,
        substrate_name=proto.substrate_name,
        substrate_smiles=proto.substrate_smiles,
        substrate_conc_um=proto.substrate_conc_um,
        km_um=proto.km_um,
        cheng_prusoff_factor=round(cp, 4),
        readout_type=proto.readout_type,
        wavelength_nm=proto.wavelength_nm,
        chromophore_product=proto.chromophore_product,
        buffer_name=proto.buffer_name,
        buffer_ph=proto.buffer_ph,
        temperature_c=proto.temperature_c,
        incubation_min=proto.incubation_min,
        solvent_cosolvent=proto.solvent_cosolvent,
        gold_standard_name=proto.gold_standard_name,
        gold_standard_smiles=proto.gold_standard_smiles,
        blank_absorbance=proto.blank_absorbance,
        control_absorbance=proto.control_absorbance,
        default_concentrations_um=[float(x) for x in (proto.default_concentrations_um or [])],
        notes=proto.notes,
        updated_at=proto.updated_at,
    )


def compute_z_prime_factor(
    control_values: Optional[list[float]],
    blank_values: Optional[list[float]],
) -> tuple[Optional[float], Optional[str]]:
    """Compute Zhang et al. (1999) Z'-factor for assay quality control."""
    if not control_values or not blank_values:
        return None, None
    if len(control_values) < 2 and len(blank_values) < 2:
        return None, None

    mu_c = float(np.mean(control_values))
    mu_b = float(np.mean(blank_values))
    sd_c = float(np.std(control_values, ddof=1)) if len(control_values) >= 2 else 0.0
    sd_b = float(np.std(blank_values, ddof=1)) if len(blank_values) >= 2 else 0.0
    denom = abs(mu_c - mu_b)
    if denom < 1e-6:
        return -9.99, "Failed / Unusable (Z' < 0)"

    z_prime = 1.0 - (3.0 * (sd_c + sd_b)) / denom
    z_prime = max(-10.0, min(1.0, z_prime))
    if z_prime >= 0.5:
        grade = "Excellent Assay (Z' >= 0.50)"
    elif z_prime >= 0.0:
        grade = "Marginal Assay (0 <= Z' < 0.50)"
    else:
        grade = "Failed / Unusable (Z' < 0)"
    return round(z_prime, 3), grade


def recommend_dilution_series_um(ic50_nm: float, n_points: int = 7) -> list[float]:
    """Recommend a practical serial dilution (µM) centered around predicted IC50."""
    ic50_um = max(ic50_nm / 1000.0, 1e-4)
    if n_points == 6:
        multipliers = [0.05, 0.2, 0.6, 1.5, 5.0, 15.0]
    elif n_points == 8:
        multipliers = [0.02, 0.06, 0.2, 0.5, 1.2, 3.0, 8.0, 20.0]
    else:
        multipliers = [0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0]

    series: list[float] = []
    for m in multipliers:
        val = ic50_um * m
        if val >= 100:
            rounded = round(val, 0)
        elif val >= 10:
            rounded = round(val, 1)
        elif val >= 1:
            rounded = round(val, 2)
        elif val >= 0.01:
            rounded = round(val, 4)
        else:
            rounded = round(val, 6)
        series.append(float(rounded))
    return series


def simulate_spectrophotometer_wells(
    pic50: float,
    pic50_low: float,
    pic50_high: float,
    *,
    concentrations_um: list[float],
    blank_absorbance: float,
    control_absorbance: float,
    hill_slope: float = 1.0,
) -> list[dict[str, float]]:
    """Simulate expected spectrophotometer OD at λ nm and % inhibition across tested concentrations."""
    ic50_nm = pic50_to_ic50_nm(pic50)
    ic50_strong_nm = pic50_to_ic50_nm(pic50_high)
    ic50_weak_nm = pic50_to_ic50_nm(pic50_low)
    delta_ctrl = max(control_absorbance - blank_absorbance, 0.0)

    def _hill(conc_nm: float, ic50_val: float) -> float:
        ratio = ic50_val / max(conc_nm, 1e-12)
        try:
            return float(100.0 / (1.0 + (ratio ** hill_slope)))
        except OverflowError:
            return 0.0

    def _od(inh_pct: float) -> float:
        return blank_absorbance + delta_ctrl * (1.0 - inh_pct / 100.0)

    wells: list[dict[str, float]] = []
    for c_um in sorted(set(float(c) for c in concentrations_um if c > 0)):
        c_nm = c_um * 1000.0
        inh = _hill(c_nm, ic50_nm)
        inh_lo = _hill(c_nm, ic50_weak_nm)
        inh_hi = _hill(c_nm, ic50_strong_nm)
        wells.append(
            {
                "conc_um": round(c_um, 5),
                "conc_nm": round(c_nm, 3),
                "inhibition_pct": round(inh, 2),
                "ci_low_pct": round(inh_lo, 2),
                "ci_high_pct": round(inh_hi, 2),
                "expected_absorbance": round(_od(inh), 4),
                "absorbance_ci_low": round(_od(inh_hi), 4),
                "absorbance_ci_high": round(_od(inh_lo), 4),
            }
        )
    return wells


def analyze_raw_spectrophotometer_assay(
    *,
    blank_absorbance: float,
    control_absorbance: float,
    points: list[dict[str, Any]],
    wavelength_nm: Optional[int] = None,
    blank_replicates: Optional[list[float]] = None,
    control_replicates: Optional[list[float]] = None,
) -> dict[str, Any]:
    """Evaluate enzyme activity QC (ΔA, S/B, Z'-factor) from single or multi-replicate raw OD readings and fit Hill IC50."""
    effective_blank = float(np.mean(blank_replicates)) if blank_replicates else float(blank_absorbance)
    effective_ctrl = float(np.mean(control_replicates)) if control_replicates else float(control_absorbance)

    net_signal = effective_ctrl - effective_blank
    s_to_b = effective_ctrl / max(effective_blank, 1e-4)
    z_prime, z_grade = compute_z_prime_factor(control_replicates, blank_replicates)
    wl_txt = f" at {wavelength_nm} nm" if wavelength_nm else ""

    if net_signal < 0.12 or s_to_b < 1.8 or (z_prime is not None and z_prime < 0.0):
        health_status = "Degraded / Inactive Enzyme"
        zp_txt = f", Z' = {z_prime:.2f}" if z_prime is not None else ""
        health_msg = (
            f"Uninhibited control window is too small or noisy (ΔA = {net_signal:.3f} AU, S/B = {s_to_b:.2f}×{zp_txt}{wl_txt}). "
            "This strongly indicates a degraded/inactive enzyme preparation, expired substrate, or buffer pH mismatch. "
            "Wet-lab IC50 cannot be reliably derived from this run; use In-Silico IC50 Recovery or repeat with fresh enzyme."
        )
    elif net_signal < 0.25 or s_to_b < 3.0 or (z_prime is not None and z_prime < 0.5):
        health_status = "Weak Signal"
        zp_txt = f", Z' = {z_prime:.2f}" if z_prime is not None else ""
        health_msg = (
            f"Marginal catalytic window (ΔA = {net_signal:.3f} AU, S/B = {s_to_b:.2f}×{zp_txt}{wl_txt}). "
            "Noise sensitivity is elevated; consider increasing enzyme concentration or incubation time."
        )
    else:
        health_status = "Healthy"
        zp_txt = f", Z' = {z_prime:.2f}" if z_prime is not None else ""
        health_msg = (
            f"Strong catalytic window (ΔA = {net_signal:.3f} AU, S/B = {s_to_b:.2f}×{zp_txt}{wl_txt}). "
            "Enzyme activity is suitable for quantitative IC50 determination."
        )

    computed_points: list[dict[str, Any]] = []
    fit_c: list[float] = []
    fit_inh: list[float] = []
    total_readings = 0

    for pt in sorted(points, key=lambda p: float(p["conc_um"])):
        c_um = float(pt["conc_um"])
        reps = pt.get("absorbances")
        if reps is not None and len(reps) > 0:
            raw_vals = [float(v) for v in reps]
        elif pt.get("absorbance") is not None:
            raw_vals = [float(pt["absorbance"])]
        else:
            continue

        total_readings += len(raw_vals)
        mean_abs = float(np.mean(raw_vals))
        sd_abs = float(np.std(raw_vals, ddof=1)) if len(raw_vals) >= 2 else None

        rep_inhs: list[float] = []
        for rv in raw_vals:
            if net_signal > 1e-5:
                inh_val = ((effective_ctrl - rv) / net_signal) * 100.0
            else:
                inh_val = 0.0
            clamped = max(-25.0, min(125.0, inh_val))
            rep_inhs.append(clamped)
            fit_c.append(c_um)
            fit_inh.append(clamped)

        mean_inh = float(np.mean(rep_inhs))
        sd_inh = float(np.std(rep_inhs, ddof=1)) if len(rep_inhs) >= 2 else None

        computed_points.append(
            {
                "conc_um": round(c_um, 5),
                "absorbance": round(mean_abs, 4),
                "absorbance_sd": round(sd_abs, 4) if sd_abs is not None else None,
                "n_replicates": len(raw_vals),
                "raw_absorbances": [round(v, 4) for v in raw_vals],
                "inhibition_pct": round(mean_inh, 2),
                "inhibition_sd": round(sd_inh, 2) if sd_inh is not None else None,
            }
        )

    fitted_ic50_um: Optional[float] = None
    fitted_ic50_nm: Optional[float] = None
    fitted_ci_low_um: Optional[float] = None
    fitted_ci_high_um: Optional[float] = None
    fitted_pic50: Optional[float] = None
    fitted_hill: Optional[float] = None
    fit_r2: Optional[float] = None
    fit_converged = False
    fit_note = ""

    n_unique_concs = len(computed_points)
    if health_status == "Degraded / Inactive Enzyme":
        fit_note = "Curve fitting skipped because enzyme control signal failed QC (ΔA < 0.12 AU, S/B < 1.8×, or Z' < 0)."
    elif n_unique_concs < 4:
        fit_note = "Provide at least 4 concentration points spanning partial-to-high inhibition to fit IC50."
    else:
        c_arr = np.array(fit_c, dtype=np.float64)
        y_arr = np.array(fit_inh, dtype=np.float64)
        span = float(np.max(y_arr) - np.min(y_arr))
        if span < 20.0 or float(np.max(y_arr)) < 35.0:
            fit_note = (
                f"Insufficient dose-response dynamic range (inhibition spans {np.min(y_arr):.1f}%–{np.max(y_arr):.1f}%). "
                "Compound did not reach 50% inhibition within tested concentrations or assay signal is flat."
            )
        else:
            def _hill_model(c: np.ndarray, log10_ic50: float, slope: float) -> np.ndarray:
                ic50_u = np.power(10.0, log10_ic50)
                return 100.0 / (1.0 + np.power(ic50_u / np.maximum(c, 1e-9), slope))

            try:
                log_min = math.log10(max(float(np.min(c_arr)) * 1e-3, 1e-9))
                log_max = math.log10(float(np.max(c_arr)) * 1e3)
                p0 = [math.log10(max(float(np.median(c_arr)), 1e-6)), 1.0]
                popt, pcov = curve_fit(
                    _hill_model,
                    c_arr,
                    y_arr,
                    p0=p0,
                    bounds=([log_min, 0.25], [log_max, 5.0]),
                    maxfev=8000,
                )
                log_ic50 = float(popt[0])
                ic50_u = float(10.0 ** log_ic50)
                slope = float(popt[1])
                y_hat = _hill_model(c_arr, log_ic50, slope)
                ss_res = float(np.sum((y_arr - y_hat) ** 2))
                ss_tot = float(np.sum((y_arr - np.mean(y_arr)) ** 2))
                r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-9 else 0.0

                if pcov is not None and np.all(np.isfinite(pcov)) and pcov[0, 0] >= 0:
                    se_log = math.sqrt(float(pcov[0, 0]))
                    fitted_ci_low_um = round(float(10.0 ** (log_ic50 - 1.96 * se_log)), 4)
                    fitted_ci_high_um = round(float(10.0 ** (log_ic50 + 1.96 * se_log)), 4)

                if math.isfinite(ic50_u) and ic50_u > 0:
                    fitted_ic50_um = round(ic50_u, 4)
                    fitted_ic50_nm = round(ic50_u * 1000.0, 2)
                    fitted_pic50 = round(ic50_nm_to_pic50(ic50_u * 1000.0), 4)
                    fitted_hill = round(slope, 3)
                    fit_r2 = round(r2, 4)
                    fit_converged = r2 >= 0.70
                    fit_note = (
                        f"Nonlinear Hill fit converged across {total_readings} readings ({n_unique_concs} concentrations): "
                        f"R² = {r2:.3f}, Hill slope = {slope:.2f}."
                        if fit_converged
                        else f"Hill fit completed with weak goodness-of-fit (R² = {r2:.3f}); inspect raw readings for assay artifacts."
                    )
            except Exception as exc:
                fit_note = f"Nonlinear Hill regression did not converge: {exc}"

    return {
        "enzyme_health_status": health_status,
        "enzyme_health_message": health_msg,
        "net_control_signal_au": round(net_signal, 4),
        "signal_to_background": round(s_to_b, 2),
        "z_prime_factor": z_prime,
        "z_prime_grade": z_grade,
        "total_readings": total_readings,
        "computed_points": computed_points,
        "fitted_ic50_um": fitted_ic50_um,
        "fitted_ic50_nm": fitted_ic50_nm,
        "fitted_ic50_ci_low_um": fitted_ci_low_um,
        "fitted_ic50_ci_high_um": fitted_ci_high_um,
        "fitted_pic50": fitted_pic50,
        "fitted_hill_slope": fitted_hill,
        "fit_r2": fit_r2,
        "fit_converged": fit_converged,
        "fit_note": fit_note,
    }


def _temperature_activity_factor(temp_c: float, opt_temp_c: float = 37.0) -> float:
    """Smooth enzyme thermal activity curve (Q10-like rise up to ~37-42 °C, thermal denaturation above 48 °C)."""
    if temp_c <= opt_temp_c:
        # Q10 ~ 1.8 across physiological range
        return float(max(0.15, 1.8 ** ((temp_c - opt_temp_c) / 10.0)))
    if temp_c <= 46.0:
        return float(1.0 + 0.015 * (temp_c - opt_temp_c))
    # Steep thermal denaturation above 46 °C
    return float(max(0.05, 1.135 * math.exp(-0.14 * (temp_c - 46.0))))


def simulate_dynamic_microplate(
    *,
    compound_name: Optional[str],
    canonical_smiles: str,
    ml_reference_ic50_nm: float,
    ci95_ic50_low_nm: float,
    ci95_ic50_high_nm: float,
    ml_model_version: str,
    ml_model_algorithm: str,
    max_tanimoto_similarity: float,
    domain_status: str,
    descriptors: dict[str, Any],
    concentrations_um: list[float],
    plate_mode: str = "replicates",
    replicates: int = 4,
    time_points_min: Optional[list[float]] = None,
    enzyme_concentration_factor: float = 1.0,
    enzyme_activity_pct: float = 100.0,
    substrate_conc_um: float = 500.0,
    km_um: float = 250.0,
    inhibition_mode: str = "competitive",
    incubation_min: float = 30.0,
    temperature_c: float = 37.0,
    hill_slope: float = 1.0,
    noise_cv_pct: float = 2.0,
    random_seed: int = 42,
    assay_protocol: Optional[AssayProtocol] = None,
) -> dict[str, Any]:
    """Simulate a dynamic N×M spectrophotometer plate (e.g., 6 or 8 concentrations × 4 replicates/times = 32 absorbances).

    Responds biophysically to changes in:
    - Inhibitor concentrations (6, 8, or custom 2–16 concentrations)
    - Enzyme amount ([E] factor) and catalytic health (% active enzyme)
    - Substrate concentration ([S]), Michaelis constant (Km), and inhibition mechanism (Cheng-Prusoff)
    - Incubation time / kinetic sampling times and assay temperature (Beer-Lambert progression)
    """
    substrate_name = assay_protocol.substrate_name if assay_protocol else "Chromogenic Substrate"
    wavelength_nm = (assay_protocol.wavelength_nm or 405) if assay_protocol else 405
    blank_base = assay_protocol.blank_absorbance if assay_protocol else 0.05
    ctrl_base = assay_protocol.control_absorbance if assay_protocol else 0.85
    ref_sub_um = (assay_protocol.substrate_conc_um or 500.0) if assay_protocol else 500.0
    ref_inc_min = (assay_protocol.incubation_min or 30.0) if assay_protocol else 30.0
    ref_temp_c = assay_protocol.temperature_c if assay_protocol else 37.0

    # 1. Cheng-Prusoff kinetic scaling from ML reference IC50 -> intrinsic Ki -> apparent IC50([S])
    ml_ref_ic50_um = ml_reference_ic50_nm / 1000.0
    cp_ref = compute_cheng_prusoff_factor(ref_sub_um, km_um)
    cp_cur = compute_cheng_prusoff_factor(substrate_conc_um, km_um)

    if inhibition_mode == "competitive":
        ratio_scale = cp_cur / max(cp_ref, 1e-6)
    elif inhibition_mode == "mixed":
        alpha_mixed = 2.0
        mix_ref = cp_ref / (1.0 + ref_sub_um / (alpha_mixed * km_um))
        mix_cur = cp_cur / (1.0 + substrate_conc_um / (alpha_mixed * km_um))
        ratio_scale = mix_cur / max(mix_ref, 1e-6)
    else:  # non_competitive: IC50 = Ki independent of [S]
        ratio_scale = 1.0

    apparent_ic50_um = max(ml_ref_ic50_um * ratio_scale, 1e-5)
    ci_low_um = max((ci95_ic50_low_nm / 1000.0) * ratio_scale, 1e-6)
    ci_high_um = max((ci95_ic50_high_nm / 1000.0) * ratio_scale, 1e-5)

    # 2. Michaelis-Menten substrate saturation & Beer-Lambert saturation kinetics
    sat_ref = ref_sub_um / (km_um + ref_sub_um)
    sat_cur = substrate_conc_um / (km_um + substrate_conc_um)
    sat_ratio = sat_cur / max(sat_ref, 1e-6)

    temp_ratio = _temperature_activity_factor(temperature_c, ref_temp_c)
    enzyme_eff = max(0.0, enzyme_concentration_factor * (enzyme_activity_pct / 100.0))

    # Calibrate Beer-Lambert progression in the initial-velocity linear regime (~20-25% pool at baseline)
    # so standard baseline endpoint OD tracks v0 linearly while high [E] or long incubation enters substrate depletion
    ref_delta = max(ctrl_base - blank_base, 0.05)
    abs_ceiling = max(3.20, ref_delta * 4.8)
    frac_ref = min(0.30, ref_delta / abs_ceiling)
    k_ref = -math.log(max(1.0 - frac_ref, 1e-4)) / max(ref_inc_min, 1e-3)
    k_ctrl = k_ref * enzyme_eff * sat_ratio * temp_ratio

    rng = np.random.default_rng(random_seed)
    noise_frac = max(0.0, noise_cv_pct / 100.0)

    def _noisy_od(true_od: float) -> float:
        if noise_frac <= 0.0:
            return round(max(0.0, min(3.8, true_od)), 4)
        sigma = max(0.002, true_od * noise_frac)
        val = float(true_od + rng.normal(0.0, sigma))
        return round(max(0.0, min(3.8, val)), 4)

    def _od_at(k_rate: float, t_min: float) -> float:
        # Cap product release by total available substrate pool scaled relative to reference
        sub_pool_cap = abs_ceiling * min(2.5, max(0.15, substrate_conc_um / max(ref_sub_um, 1e-3)))
        eff_cap = min(3.2, sub_pool_cap)
        if k_rate <= 0.0 or t_min <= 0.0:
            return blank_base
        return blank_base + eff_cap * (1.0 - math.exp(-k_rate * t_min))

    sorted_concs = sorted({round(float(c), 5) for c in concentrations_um if c > 0})
    if plate_mode == "time_course":
        times = sorted({round(float(t), 2) for t in (time_points_min or [5.0, 10.0, 20.0, 30.0]) if t > 0})
        col_labels = [f"{t:g} min" for t in times]
        blank_vals = [_noisy_od(blank_base) for _ in times]
        ctrl_vals = [_noisy_od(_od_at(k_ctrl, t)) for t in times]
        endpoint_ctrl = ctrl_vals[-1]
        endpoint_blank = blank_vals[-1]
    else:
        col_labels = [f"Rep {i + 1}" for i in range(replicates)]
        blank_vals = [_noisy_od(blank_base) for _ in range(replicates)]
        ctrl_true = _od_at(k_ctrl, incubation_min)
        ctrl_vals = [_noisy_od(ctrl_true) for _ in range(replicates)]
        endpoint_ctrl = float(np.mean(ctrl_vals))
        endpoint_blank = float(np.mean(blank_vals))

    rows_out: list[dict[str, Any]] = []
    fit_points_payload: list[dict[str, Any]] = []
    delta_end = max(endpoint_ctrl - endpoint_blank, 1e-6)

    for idx, c_um in enumerate(sorted_concs):
        row_letter = chr(65 + (idx % 26))
        ratio = apparent_ic50_um / max(c_um, 1e-12)
        try:
            exp_inh = 100.0 / (1.0 + (ratio ** hill_slope))
        except OverflowError:
            exp_inh = 0.0
        residual_frac = max(0.0, 1.0 - exp_inh / 100.0)
        k_sample = k_ctrl * residual_frac

        if plate_mode == "time_course":
            sample_vals = [_noisy_od(_od_at(k_sample, t)) for t in times]
            mean_abs = float(np.mean(sample_vals))
            sd_abs = float(np.std(sample_vals, ddof=1)) if len(sample_vals) >= 2 else 0.0
            end_abs = sample_vals[-1]
            obs_inh = max(-25.0, min(125.0, ((endpoint_ctrl - end_abs) / delta_end) * 100.0)) if (endpoint_ctrl - endpoint_blank) > 1e-4 else 0.0
            # Initial velocity slope v0 = (A(t1) - A_blank) / t1 (AU/min)
            v0 = round(max(0.0, (sample_vals[0] - blank_vals[0]) / max(times[0], 1e-3)), 5)
            fit_points_payload.append({"conc_um": c_um, "absorbance": end_abs})
        else:
            sample_true = _od_at(k_sample, incubation_min)
            sample_vals = [_noisy_od(sample_true) for _ in range(replicates)]
            mean_abs = float(np.mean(sample_vals))
            sd_abs = float(np.std(sample_vals, ddof=1)) if len(sample_vals) >= 2 else 0.0
            obs_inh = max(-25.0, min(125.0, ((endpoint_ctrl - mean_abs) / delta_end) * 100.0)) if (endpoint_ctrl - endpoint_blank) > 1e-4 else 0.0
            v0 = round(max(0.0, (mean_abs - endpoint_blank) / max(incubation_min, 1e-3)), 5)
            fit_points_payload.append({"conc_um": c_um, "absorbances": sample_vals})

        rows_out.append(
            {
                "row_label": f"Row {row_letter}",
                "conc_um": c_um,
                "absorbances": sample_vals,
                "mean_absorbance": round(mean_abs, 4),
                "sd_absorbance": round(sd_abs, 4),
                "inhibition_pct": round(obs_inh, 2),
                "expected_inhibition_pct": round(exp_inh, 2),
                "initial_velocity_au_per_min": v0,
            }
        )

    # Run our real QC + nonlinear Hill fitter on the simulated plate to verify recoverability!
    qc_analysis = analyze_raw_spectrophotometer_assay(
        blank_absorbance=endpoint_blank,
        control_absorbance=endpoint_ctrl,
        points=fit_points_payload,
        wavelength_nm=wavelength_nm,
        blank_replicates=blank_vals if plate_mode == "replicates" else None,
        control_replicates=ctrl_vals if plate_mode == "replicates" else None,
    )

    total_sample_abs = sum(len(r["absorbances"]) for r in rows_out)

    return {
        "compound_name": compound_name,
        "canonical_smiles": canonical_smiles,
        "substrate_name": substrate_name,
        "wavelength_nm": wavelength_nm,
        "plate_mode": plate_mode,
        "column_labels": col_labels,
        "total_sample_absorbances": total_sample_abs,
        "blank_absorbances": blank_vals,
        "control_absorbances": ctrl_vals,
        "blank_mean_au": round(endpoint_blank, 4),
        "control_mean_au": round(endpoint_ctrl, 4),
        "net_control_signal_au": qc_analysis["net_control_signal_au"],
        "signal_to_background": qc_analysis["signal_to_background"],
        "z_prime_factor": qc_analysis["z_prime_factor"],
        "enzyme_health_status": qc_analysis["enzyme_health_status"],
        "enzyme_health_message": qc_analysis["enzyme_health_message"],
        "inhibition_mode": inhibition_mode,
        "cheng_prusoff_factor": round(cp_cur, 4),
        "michaelis_saturation_pct": round(sat_cur * 100.0, 1),
        "ml_model_version": ml_model_version,
        "ml_model_algorithm": ml_model_algorithm,
        "ml_reference_ic50_um": round(ml_ref_ic50_um, 4),
        "dynamic_apparent_ic50_um": round(apparent_ic50_um, 4),
        "dynamic_apparent_ic50_nm": round(apparent_ic50_um * 1000.0, 2),
        "ci95_ic50_low_um": round(ci_low_um, 4),
        "ci95_ic50_high_um": round(ci_high_um, 4),
        "fitted_ic50_from_plate_um": qc_analysis["fitted_ic50_um"],
        "fitted_plate_r2": qc_analysis["fit_r2"],
        "max_tanimoto_similarity": max_tanimoto_similarity,
        "domain_status": domain_status,
        "descriptors": descriptors,
        "rows": rows_out,
    }
