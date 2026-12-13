"""Cheminformatics-specific positive-definite Tanimoto kernel SVR & Gaussian Process regressors.

Implements exact Tanimoto (Jaccard) kernel on binary molecular fingerprints [ECFP4 + MACCS]
combined via convex weight `fp_weight` with an RBF kernel over standardized continuous
physicochemical descriptors. Both estimators are scikit-learn compatible and picklable.
"""

from __future__ import annotations

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

from app.services.chemistry import BINARY_FP_NBITS


def _tanimoto_kernel_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """Compute exact positive-definite Tanimoto similarity matrix K(A, B) in [0, 1]."""
    A64 = np.asarray(A, dtype=np.float64)
    B64 = np.asarray(B, dtype=np.float64)
    dot = A64 @ B64.T
    norm_a = np.sum(A64 * A64, axis=1, keepdims=True)
    norm_b = np.sum(B64 * B64, axis=1, keepdims=True).T
    denom = norm_a + norm_b - dot
    return np.divide(dot, denom, out=np.zeros_like(dot), where=denom > 1e-12)


def _rbf_kernel_matrix(A: np.ndarray, B: np.ndarray, length_scale: float) -> np.ndarray:
    """Compute isotropic Gaussian RBF kernel exp(-||a - b||^2 / (2 * l^2))."""
    A64 = np.asarray(A, dtype=np.float64)
    B64 = np.asarray(B, dtype=np.float64)
    sq_a = np.sum(A64 * A64, axis=1, keepdims=True)
    sq_b = np.sum(B64 * B64, axis=1, keepdims=True).T
    sq_dist = np.maximum(sq_a + sq_b - 2.0 * (A64 @ B64.T), 0.0)
    return np.exp(-sq_dist / (2.0 * max(length_scale, 1e-3) ** 2))


def _hybrid_chemical_kernel(
    X1: np.ndarray,
    X2: np.ndarray,
    *,
    n_fp_bits: int,
    fp_weight: float,
    desc_scaler: StandardScaler,
    desc_length_scale: float,
) -> np.ndarray:
    """Convex combination of exact Tanimoto kernel (fingerprints) and RBF kernel (descriptors)."""
    k_fp = _tanimoto_kernel_matrix(X1[:, :n_fp_bits], X2[:, :n_fp_bits])
    if fp_weight >= 0.999 or X1.shape[1] <= n_fp_bits:
        return k_fp
    d1 = desc_scaler.transform(X1[:, n_fp_bits:])
    d2 = desc_scaler.transform(X2[:, n_fp_bits:])
    k_desc = _rbf_kernel_matrix(d1, d2, length_scale=desc_length_scale)
    return fp_weight * k_fp + (1.0 - fp_weight) * k_desc


class TanimotoSVR(BaseEstimator, RegressorMixin):
    """Support Vector Regression with exact hybrid Tanimoto + Descriptor RBF kernel."""

    def __init__(
        self,
        C: float = 3.0,
        epsilon: float = 0.1,
        fp_weight: float = 0.85,
        desc_length_scale: float = 3.0,
        n_fp_bits: int = BINARY_FP_NBITS,
    ) -> None:
        self.C = C
        self.epsilon = epsilon
        self.fp_weight = fp_weight
        self.desc_length_scale = desc_length_scale
        self.n_fp_bits = n_fp_bits

    def fit(self, X: np.ndarray, y: np.ndarray) -> "TanimotoSVR":
        X_arr = np.asarray(X, dtype=np.float32)
        y_arr = np.asarray(y, dtype=np.float64)
        self.X_train_ = X_arr
        self.desc_scaler_ = StandardScaler()
        if X_arr.shape[1] > self.n_fp_bits:
            self.desc_scaler_.fit(X_arr[:, self.n_fp_bits :])

        K_train = _hybrid_chemical_kernel(
            X_arr,
            X_arr,
            n_fp_bits=self.n_fp_bits,
            fp_weight=self.fp_weight,
            desc_scaler=self.desc_scaler_,
            desc_length_scale=self.desc_length_scale,
        )
        self.svr_ = SVR(kernel="precomputed", C=self.C, epsilon=self.epsilon)
        self.svr_.fit(K_train, y_arr)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        X_arr = np.asarray(X, dtype=np.float32)
        K_test = _hybrid_chemical_kernel(
            X_arr,
            self.X_train_,
            n_fp_bits=self.n_fp_bits,
            fp_weight=self.fp_weight,
            desc_scaler=self.desc_scaler_,
            desc_length_scale=self.desc_length_scale,
        )
        return self.svr_.predict(K_test)


class TanimotoGPR(BaseEstimator, RegressorMixin):
    """Exact Bayesian Gaussian Process Regressor with hybrid Tanimoto + Descriptor RBF kernel.

    Provides closed-form posterior mean AND mathematically principled posterior standard deviation
    sigma(x) that naturally widens as query molecules depart from training scaffolds.
    """

    def __init__(
        self,
        alpha: float = 0.15,
        signal_variance: float = 1.0,
        fp_weight: float = 0.85,
        desc_length_scale: float = 3.0,
        n_fp_bits: int = BINARY_FP_NBITS,
    ) -> None:
        self.alpha = alpha
        self.signal_variance = signal_variance
        self.fp_weight = fp_weight
        self.desc_length_scale = desc_length_scale
        self.n_fp_bits = n_fp_bits

    def fit(self, X: np.ndarray, y: np.ndarray) -> "TanimotoGPR":
        X_arr = np.asarray(X, dtype=np.float32)
        y_arr = np.asarray(y, dtype=np.float64)
        self.X_train_ = X_arr
        self.y_mean_ = float(np.mean(y_arr))
        self.y_std_ = float(np.std(y_arr)) if float(np.std(y_arr)) > 1e-8 else 1.0
        y_norm = (y_arr - self.y_mean_) / self.y_std_

        self.desc_scaler_ = StandardScaler()
        if X_arr.shape[1] > self.n_fp_bits:
            self.desc_scaler_.fit(X_arr[:, self.n_fp_bits :])

        K = self.signal_variance * _hybrid_chemical_kernel(
            X_arr,
            X_arr,
            n_fp_bits=self.n_fp_bits,
            fp_weight=self.fp_weight,
            desc_scaler=self.desc_scaler_,
            desc_length_scale=self.desc_length_scale,
        )
        # Add observation noise variance alpha on diagonal
        K[np.diag_indices_from(K)] += max(self.alpha, 1e-4)
        self.L_ = cho_factor(K, lower=True, check_finite=False)
        self.alpha_vec_ = cho_solve(self.L_, y_norm, check_finite=False)
        return self

    def predict(self, X: np.ndarray, return_std: bool = False):
        X_arr = np.asarray(X, dtype=np.float32)
        K_star = self.signal_variance * _hybrid_chemical_kernel(
            X_arr,
            self.X_train_,
            n_fp_bits=self.n_fp_bits,
            fp_weight=self.fp_weight,
            desc_scaler=self.desc_scaler_,
            desc_length_scale=self.desc_length_scale,
        )
        mean_norm = K_star @ self.alpha_vec_
        mean = mean_norm * self.y_std_ + self.y_mean_

        if not return_std:
            return mean

        # Posterior variance: k(x*, x*) - k*^T (K + alpha I)^-1 k* + alpha (predictive observation noise)
        v = cho_solve(self.L_, K_star.T, check_finite=False)
        k_diag = np.full(X_arr.shape[0], self.signal_variance + self.alpha, dtype=np.float64)
        var_norm = np.maximum(k_diag - np.sum(K_star * v.T, axis=1), 1e-6)
        std = np.sqrt(var_norm) * self.y_std_
        return mean, std


class LearnedStackingRegressor(BaseEstimator, RegressorMixin):
    """Picklable meta-regressor combining fitted base QSAR estimators via learned RidgeCV weights."""

    def __init__(self, base_names: list[str], base_models: dict, meta_model) -> None:
        self.base_names = base_names
        self.base_models = base_models
        self.meta_model = meta_model

    def predict(self, X: np.ndarray) -> np.ndarray:
        cols = [np.asarray(self.base_models[name].predict(X), dtype=np.float64) for name in self.base_names]
        Z = np.column_stack(cols)
        return self.meta_model.predict(Z)
