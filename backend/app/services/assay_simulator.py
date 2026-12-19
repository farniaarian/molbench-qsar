"""Enzymatic assay kinetics (Cheng-Prusoff), virtual spectrophotometer simulator, and raw OD QC fitter."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
from scipy.optimize import curve_fit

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


def recommend_dilution_series_um(ic50_nm: float) -> list[float]:
    """Recommend a practical 7-point serial dilution (µM) centered around predicted IC50."""
    ic50_um = max(ic50_nm / 1000.0, 1e-4)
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
        # Higher inhibition -> lower absorbance (less chromophore product released)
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
    points: list[dict[str, float]],
    wavelength_nm: Optional[int] = None,
) -> dict[str, Any]:
    """Evaluate enzyme activity QC from raw OD readings and attempt nonlinear Hill IC50 fitting."""
    net_signal = control_absorbance - blank_absorbance
    s_to_b = control_absorbance / max(blank_absorbance, 1e-4)
    wl_txt = f" at {wavelength_nm} nm" if wavelength_nm else ""

    if net_signal < 0.12 or s_to_b < 1.8:
        health_status = "Degraded / Inactive Enzyme"
        health_msg = (
            f"Uninhibited control window is too small (ΔA = {net_signal:.3f} AU, S/B = {s_to_b:.2f}×{wl_txt}). "
            "This strongly indicates a degraded/inactive enzyme preparation, expired substrate, or buffer pH mismatch. "
            "Wet-lab IC50 cannot be reliably derived from this run; use In-Silico IC50 Recovery or repeat with fresh enzyme."
        )
    elif net_signal < 0.25 or s_to_b < 3.0:
        health_status = "Weak Signal"
        health_msg = (
            f"Marginal catalytic window (ΔA = {net_signal:.3f} AU, S/B = {s_to_b:.2f}×{wl_txt}). "
            "Noise sensitivity is elevated; consider increasing enzyme concentration or incubation time."
        )
    else:
        health_status = "Healthy"
        health_msg = (
            f"Strong catalytic window (ΔA = {net_signal:.3f} AU, S/B = {s_to_b:.2f}×{wl_txt}). "
            "Enzyme activity is suitable for quantitative IC50 determination."
        )

    computed_points: list[dict[str, float]] = []
    valid_c: list[float] = []
    valid_inh: list[float] = []

    for pt in sorted(points, key=lambda p: p["conc_um"]):
        c_um = float(pt["conc_um"])
        abs_val = float(pt["absorbance"])
        if net_signal > 1e-5:
            inh_pct = ((control_absorbance - abs_val) / net_signal) * 100.0
        else:
            inh_pct = 0.0
        clamped_inh = max(-25.0, min(125.0, inh_pct))
        computed_points.append(
            {
                "conc_um": round(c_um, 5),
                "absorbance": round(abs_val, 4),
                "inhibition_pct": round(clamped_inh, 2),
            }
        )
        valid_c.append(c_um)
        valid_inh.append(clamped_inh)

    fitted_ic50_um: Optional[float] = None
    fitted_ic50_nm: Optional[float] = None
    fitted_pic50: Optional[float] = None
    fitted_hill: Optional[float] = None
    fit_r2: Optional[float] = None
    fit_converged = False
    fit_note = ""

    if health_status == "Degraded / Inactive Enzyme":
        fit_note = "Curve fitting skipped because enzyme control signal failed QC (ΔA < 0.12 AU or S/B < 1.8×)."
    elif len(valid_c) < 4:
        fit_note = "Provide at least 4 concentration–absorbance points spanning partial-to-high inhibition to fit IC50."
    else:
        c_arr = np.array(valid_c, dtype=np.float64)
        y_arr = np.array(valid_inh, dtype=np.float64)
        span = float(np.max(y_arr) - np.min(y_arr))
        if span < 20.0 or float(np.max(y_arr)) < 35.0:
            fit_note = (
                f"Insufficient dose-response dynamic range (inhibition spans {np.min(y_arr):.1f}%–{np.max(y_arr):.1f}%). "
                "Compound did not reach 50% inhibition within tested concentrations or assay signal is flat."
            )
        else:
            def _hill_model(c: np.ndarray, ic50_u: float, slope: float) -> np.ndarray:
                return 100.0 / (1.0 + np.power(ic50_u / np.maximum(c, 1e-9), slope))

            try:
                p0 = [float(np.median(c_arr)), 1.0]
                bounds = ([float(np.min(c_arr)) * 1e-3, 0.2], [float(np.max(c_arr)) * 1e3, 5.0])
                popt, _ = curve_fit(_hill_model, c_arr, y_arr, p0=p0, bounds=bounds, maxfev=5000)
                ic50_u = float(popt[0])
                slope = float(popt[1])
                y_hat = _hill_model(c_arr, ic50_u, slope)
                ss_res = float(np.sum((y_arr - y_hat) ** 2))
                ss_tot = float(np.sum((y_arr - np.mean(y_arr)) ** 2))
                r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-9 else 0.0

                if math.isfinite(ic50_u) and ic50_u > 0:
                    fitted_ic50_um = round(ic50_u, 4)
                    fitted_ic50_nm = round(ic50_u * 1000.0, 2)
                    fitted_pic50 = round(ic50_nm_to_pic50(ic50_u * 1000.0), 4)
                    fitted_hill = round(slope, 3)
                    fit_r2 = round(r2, 4)
                    fit_converged = r2 >= 0.70
                    fit_note = (
                        f"Nonlinear Hill fit converged (R² = {r2:.3f}, Hill slope = {slope:.2f})."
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
        "computed_points": computed_points,
        "fitted_ic50_um": fitted_ic50_um,
        "fitted_ic50_nm": fitted_ic50_nm,
        "fitted_pic50": fitted_pic50,
        "fitted_hill_slope": fitted_hill,
        "fit_r2": fit_r2,
        "fit_converged": fit_converged,
        "fit_note": fit_note,
    }
