"""DeepSurv Cox Proportional Hazards neural survival model architecture, training, and inference."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import torch
import torch.nn as nn

from app.core.config import get_settings
from app.ml.feature_engineering import FEATURE_NAMES


class DeepSurvNet(nn.Module):
    """Multi-layer perceptron predicting log-risk hazard for Cox survival analysis."""

    def __init__(self, in_features: int, hidden_dims: Tuple[int, ...] = (64, 32), dropout: float = 0.2):
        super().__init__()
        layers: List[nn.Module] = []
        prev_dim = in_features
        for h_dim in hidden_dims:
            layers.append(nn.Linear(prev_dim, h_dim))
            layers.append(nn.ReLU())
            layers.append(nn.Dropout(dropout))
            prev_dim = h_dim
        layers.append(nn.Linear(prev_dim, 1))
        self.network = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.network(x).squeeze(-1)


def cox_ph_loss(log_risk: torch.Tensor, durations: torch.Tensor, events: torch.Tensor) -> torch.Tensor:
    """Negative Cox partial log-likelihood with right-censoring support."""
    order = torch.argsort(durations, descending=True)
    sorted_risk = log_risk[order]
    sorted_events = events[order]

    # Log-sum-exp over risk sets for numerical stability
    max_risk = torch.max(sorted_risk)
    exp_risk = torch.exp(sorted_risk - max_risk)
    cum_exp = torch.cumsum(exp_risk, dim=0)
    log_cum_hazard = torch.log(cum_exp + 1e-8) + max_risk

    uncensored_mask = sorted_events > 0
    if torch.sum(uncensored_mask) == 0:
        return torch.sum(log_risk * 0.0)
    partial_ll = sorted_risk[uncensored_mask] - log_cum_hazard[uncensored_mask]
    return -torch.mean(partial_ll)


def compute_concordance_index(
    durations: np.ndarray, events: np.ndarray, risk_scores: np.ndarray
) -> float:
    """Compute Harrell's Concordance Index (C-index) for survival evaluation."""
    concordant = 0.0
    permissible = 0.0
    n = len(durations)
    for i in range(n):
        for j in range(i + 1, n):
            if durations[i] == durations[j]:
                continue
            if durations[i] < durations[j] and events[i] == 1:
                permissible += 1.0
                if risk_scores[i] > risk_scores[j]:
                    concordant += 1.0
                elif risk_scores[i] == risk_scores[j]:
                    concordant += 0.5
            elif durations[j] < durations[i] and events[j] == 1:
                permissible += 1.0
                if risk_scores[j] > risk_scores[i]:
                    concordant += 1.0
                elif risk_scores[j] == risk_scores[i]:
                    concordant += 0.5
    return round(concordant / permissible, 4) if permissible > 0 else 0.5


def _estimate_breslow_baseline(
    durations: np.ndarray, events: np.ndarray, log_risks: np.ndarray
) -> List[Dict[str, float]]:
    """Estimate cumulative baseline survival S0(t) at unique event times."""
    order = np.argsort(durations)
    d_sorted = durations[order]
    e_sorted = events[order]
    exp_r = np.exp(log_risks[order])

    unique_times = np.unique(d_sorted[e_sorted == 1])
    cum_h0 = 0.0
    curve: List[Dict[str, float]] = [{"time_days": 0.0, "baseline_survival": 1.0}]
    for t in unique_times:
        d_t = np.sum((d_sorted == t) & (e_sorted == 1))
        risk_set = np.sum(exp_r[d_sorted >= t])
        if risk_set > 0:
            cum_h0 += float(d_t) / float(risk_set)
        curve.append({"time_days": float(t), "baseline_survival": float(np.exp(-cum_h0))})
    return curve


def _survival_at_horizon(
    baseline_curve: List[Dict[str, float]], log_risk: float, target_days: float
) -> float:
    """Compute S(t|x) = S0(t)^exp(log_risk) for a given horizon in days."""
    s0 = 1.0
    for pt in baseline_curve:
        if pt["time_days"] <= target_days:
            s0 = pt["baseline_survival"]
        else:
            break
    prob = float(np.power(max(min(s0, 1.0), 1e-6), np.exp(np.clip(log_risk, -5.0, 5.0))))
    return round(max(0.0, min(1.0, prob)), 4)


def get_deepsurv_artifact_paths() -> Tuple[Path, Path]:
    settings = get_settings()
    survival_dir = settings.models_path / "survival"
    survival_dir.mkdir(parents=True, exist_ok=True)
    return survival_dir / "deepsurv_checkpoint.pt", survival_dir / "deepsurv_metadata.json"


def get_deepsurv_status() -> Dict[str, Any]:
    """Return explicit readiness status of DeepSurv without fabricating predictions."""
    ckpt_path, meta_path = get_deepsurv_artifact_paths()
    if ckpt_path.exists() and meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return {"trained": True, "status": "TRAINED", **meta}
    return {
        "trained": False,
        "status": "MODEL_NOT_TRAINED",
        "demonstration_mode": True,
        "architecture": "DeepSurvNet (CoxPH MLP: 15 -> 64 -> 32 -> 1)",
        "required_columns": FEATURE_NAMES + ["survival_time_days", "event_observed"],
        "message": (
            "No clinically governed trained DeepSurv model is available. "
            "Synthetic demonstration patients are NOT used for survival model training. "
            "Upload or provide a separately curated survival cohort to train DeepSurv."
        ),
    }


def train_deepsurv_from_dataframe(
    df: pd.DataFrame,
    epochs: int = 80,
    lr: float = 1e-3,
    cohort_name: str = "external_governed_cohort",
) -> Dict[str, Any]:
    """Train, validate, and test DeepSurv with strict split separation."""
    required = set(FEATURE_NAMES + ["survival_time_days", "event_observed"])
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Training dataset missing required columns: {missing}")
    if len(df) < 30:
        raise ValueError("DeepSurv cohort training requires at least 30 patient survival records.")

    X = df[FEATURE_NAMES].to_numpy(dtype=np.float32)
    T = df["survival_time_days"].to_numpy(dtype=np.float32)
    E = df["event_observed"].to_numpy(dtype=np.float32)

    X_train, X_temp, T_train, T_temp, E_train, E_temp = train_test_split(
        X, T, E, test_size=0.30, random_state=42
    )
    X_val, X_test, T_val, T_test, E_val, E_test = train_test_split(
        X_temp, T_temp, E_temp, test_size=0.50, random_state=42
    )

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)

    model = DeepSurvNet(in_features=len(FEATURE_NAMES))
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)

    x_tr_t = torch.tensor(X_train_s, dtype=torch.float32)
    t_tr_t = torch.tensor(T_train, dtype=torch.float32)
    e_tr_t = torch.tensor(E_train, dtype=torch.float32)

    model.train()
    for _ in range(epochs):
        optimizer.zero_grad()
        risk = model(x_tr_t)
        loss = cox_ph_loss(risk, t_tr_t, e_tr_t)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        train_risk = model(x_tr_t).numpy()
        val_risk = model(torch.tensor(X_val_s, dtype=torch.float32)).numpy()
        test_risk = model(torch.tensor(X_test_s, dtype=torch.float32)).numpy()

    metrics = {
        "train_c_index": compute_concordance_index(T_train, E_train, train_risk),
        "val_c_index": compute_concordance_index(T_val, E_val, val_risk),
        "test_c_index": compute_concordance_index(T_test, E_test, test_risk),
        "split_sizes": {"train": len(X_train), "validation": len(X_val), "test": len(X_test)},
    }
    baseline_curve = _estimate_breslow_baseline(T_train, E_train, train_risk)

    ckpt_path, meta_path = get_deepsurv_artifact_paths()
    version = f"deepsurv-v1-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    torch.save(
        {
            "state_dict": model.state_dict(),
            "scaler_mean": scaler.mean_.tolist(),
            "scaler_scale": scaler.scale_.tolist(),
            "feature_names": FEATURE_NAMES,
            "baseline_curve": baseline_curve,
            "background_sample": X_train_s[: min(50, len(X_train_s))].tolist(),
        },
        ckpt_path,
    )
    meta = {
        "model_version": version,
        "cohort_name": cohort_name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
        "feature_names": FEATURE_NAMES,
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return {"status": "TRAINED", **meta}


def predict_patient_survival(feature_vector: np.ndarray) -> Dict[str, Any]:
    """Run DeepSurv survival inference if a trained checkpoint exists; otherwise return untrained status."""
    ckpt_path, meta_path = get_deepsurv_artifact_paths()
    if not ckpt_path.exists() or not meta_path.exists():
        status_info = get_deepsurv_status()
        return {
            "status": "MODEL_NOT_TRAINED",
            "model_version": "untrained-deepsurv-interface",
            "prediction_data": {
                "demonstration_mode": True,
                "message": status_info["message"],
                "architecture": status_info["architecture"],
                "horizons": {"1_year": None, "3_year": None, "5_year": None},
                "survival_curve": [],
                "input_features_prepared": dict(zip(FEATURE_NAMES, [float(v) for v in feature_vector])),
            },
        }

    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    mean = np.array(ckpt["scaler_mean"], dtype=np.float32)
    scale = np.where(np.array(ckpt["scaler_scale"], dtype=np.float32) == 0, 1.0, ckpt["scaler_scale"])
    x_scaled = ((feature_vector - mean) / scale).reshape(1, -1)

    model = DeepSurvNet(in_features=len(FEATURE_NAMES))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    with torch.no_grad():
        log_risk = float(model(torch.tensor(x_scaled, dtype=torch.float32)).item())

    baseline_curve = ckpt["baseline_curve"]
    horizons = {
        "1_year": _survival_at_horizon(baseline_curve, log_risk, 365.0),
        "3_year": _survival_at_horizon(baseline_curve, log_risk, 1095.0),
        "5_year": _survival_at_horizon(baseline_curve, log_risk, 1825.0),
    }
    curve_points = [
        {
            "month": m,
            "survival_probability": _survival_at_horizon(baseline_curve, log_risk, m * 30.4375),
        }
        for m in [0, 6, 12, 24, 36, 48, 60]
    ]

    return {
        "status": "PREDICTED",
        "model_version": meta["model_version"],
        "prediction_data": {
            "demonstration_mode": False,
            "log_hazard_ratio": round(log_risk, 4),
            "horizons": horizons,
            "survival_curve": curve_points,
            "cohort_metrics": meta["metrics"],
            "input_features": dict(zip(FEATURE_NAMES, [float(v) for v in feature_vector])),
        },
    }
