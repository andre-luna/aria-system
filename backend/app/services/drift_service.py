"""
ARIA V2 — Drift Monitoring Service (Evidently AI)

Monitors data drift and model performance degradation in production.
Compares current sensor data distributions against a reference baseline
(first 30 days of operation) and triggers alerts when drift is detected.

Drift detection is critical in industrial settings because:
  - Seasonal changes affect ambient temperatures (cooling water)
  - Equipment aging gradually shifts normal operating ranges
  - Process changes (load variations) alter sensor distributions
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd

from app.core.logging import get_logger

logger = get_logger(__name__)

# Features monitored for drift
MONITORED_FEATURES = [
    "suction_pressure",
    "discharge_pressure",
    "oil_pressure",
    "suction_temp",
    "discharge_temp",
    "cooling_water_in_temp",
    "cooling_water_out_temp",
    "compressor_current",
]

# Drift alert thresholds
DRIFT_SCORE_WARNING  = 0.25   # 25% of features drifted = warning
DRIFT_SCORE_CRITICAL = 0.50   # 50% of features drifted = critical


class DriftService:
    """
    Computes data drift reports using Evidently AI.

    Architecture:
    - Reference dataset: first 30 days of operation (stable baseline)
    - Current dataset: sliding window of last 24h (configurable)
    - Report: per-feature drift scores + overall drift flag
    - Storage: drift_reports table in TimescaleDB
    """

    def __init__(self) -> None:
        self._evidently_available = self._check_evidently()

    def compute_drift_report(
        self,
        reference_df: pd.DataFrame,
        current_df: pd.DataFrame,
        chiller_id: str | None = None,
        window_hours: int = 24,
    ) -> dict[str, Any]:
        """
        Compute a drift report comparing reference vs current distributions.

        Returns a structured report with:
            - drift_detected: bool
            - drift_score: float (fraction of features that drifted)
            - drifted_features: list of feature names
            - per_feature: dict with per-feature drift scores
            - alert_level: 'normal' | 'warning' | 'critical'
            - report_json: full Evidently report (for storage)
        """
        if reference_df.empty or current_df.empty:
            return self._empty_report(chiller_id, "Insufficient data for drift analysis")

        # Ensure we only use monitored features that exist in both datasets
        features = [f for f in MONITORED_FEATURES
                    if f in reference_df.columns and f in current_df.columns]

        if not features:
            return self._empty_report(chiller_id, "No common features found")

        ref = reference_df[features].dropna()
        cur = current_df[features].dropna()

        if len(ref) < 100 or len(cur) < 50:
            return self._empty_report(
                chiller_id,
                f"Insufficient rows: ref={len(ref)}, cur={len(cur)} (min 100/50)"
            )

        if self._evidently_available:
            return self._compute_with_evidently(ref, cur, features, chiller_id, window_hours)
        else:
            return self._compute_statistical_fallback(ref, cur, features, chiller_id, window_hours)

    def _compute_with_evidently(
        self,
        ref: pd.DataFrame,
        cur: pd.DataFrame,
        features: list[str],
        chiller_id: str | None,
        window_hours: int,
    ) -> dict[str, Any]:
        """Compute drift using Evidently AI (preferred method)."""
        try:
            from evidently import ColumnMapping
            from evidently.report import Report
            from evidently.metric_preset import DataDriftPreset
            from evidently.metrics import DataDriftTable

            column_mapping = ColumnMapping(numerical_features=features)

            report = Report(metrics=[
                DataDriftPreset(),
                DataDriftTable(),
            ])
            report.run(
                reference_data=ref,
                current_data=cur,
                column_mapping=column_mapping,
            )

            report_dict = report.as_dict()

            # Extract drift summary
            drift_summary = report_dict.get("metrics", [{}])[0].get("result", {})
            drift_detected = drift_summary.get("dataset_drift", False)
            drifted_count  = drift_summary.get("number_of_drifted_columns", 0)
            total_features = drift_summary.get("number_of_columns", len(features))
            drift_score    = drifted_count / max(total_features, 1)

            # Extract per-feature details
            per_feature = {}
            for metric in report_dict.get("metrics", []):
                if metric.get("metric") == "DataDriftTable":
                    for col, stats in metric.get("result", {}).get("drift_by_columns", {}).items():
                        per_feature[col] = {
                            "drift_detected": stats.get("drift_detected", False),
                            "drift_score":    round(stats.get("drift_score", 0.0), 4),
                            "stattest":       stats.get("stattest_name", "unknown"),
                            "p_value":        round(stats.get("p_value", 1.0), 4),
                        }

            drifted_features = [f for f, s in per_feature.items() if s.get("drift_detected")]
            alert_level = self._compute_alert_level(drift_score)

            return {
                "chiller_id":        chiller_id,
                "drift_detected":    drift_detected,
                "drift_score":       round(drift_score, 4),
                "drifted_features":  drifted_features,
                "per_feature":       per_feature,
                "alert_level":       alert_level,
                "window_hours":      window_hours,
                "reference_rows":    len(ref),
                "current_rows":      len(cur),
                "computed_at":       datetime.now(timezone.utc).isoformat(),
                "method":            "evidently",
                "report_json":       json.dumps(report_dict),
            }

        except Exception as e:
            logger.warning(f"Evidently drift computation failed: {e}. Falling back to statistical tests.")
            return self._compute_statistical_fallback(ref, cur, features, chiller_id, window_hours)

    def _compute_statistical_fallback(
        self,
        ref: pd.DataFrame,
        cur: pd.DataFrame,
        features: list[str],
        chiller_id: str | None,
        window_hours: int,
    ) -> dict[str, Any]:
        """
        Statistical fallback using KS test and PSI when Evidently is unavailable.
        Kolmogorov-Smirnov test is robust for continuous distributions.
        """
        from scipy import stats as scipy_stats

        per_feature: dict[str, Any] = {}
        drifted_features: list[str] = []

        for feature in features:
            ref_vals = ref[feature].dropna().values
            cur_vals = cur[feature].dropna().values

            if len(ref_vals) < 10 or len(cur_vals) < 10:
                continue

            # KS test
            ks_stat, p_value = scipy_stats.ks_2samp(ref_vals, cur_vals)

            # PSI (Population Stability Index)
            psi = self._compute_psi(ref_vals, cur_vals)

            # Drift detected if KS p-value < 0.05 OR PSI > 0.2
            drift_detected = (p_value < 0.05) or (psi > 0.2)

            per_feature[feature] = {
                "drift_detected": drift_detected,
                "drift_score":    round(float(ks_stat), 4),
                "stattest":       "ks_2samp",
                "p_value":        round(float(p_value), 4),
                "psi":            round(float(psi), 4),
                "ref_mean":       round(float(ref_vals.mean()), 3),
                "cur_mean":       round(float(cur_vals.mean()), 3),
                "mean_shift_pct": round(float(abs(cur_vals.mean() - ref_vals.mean()) / (abs(ref_vals.mean()) + 1e-8) * 100), 2),
            }

            if drift_detected:
                drifted_features.append(feature)

        drift_score = len(drifted_features) / max(len(features), 1)
        alert_level = self._compute_alert_level(drift_score)

        return {
            "chiller_id":        chiller_id,
            "drift_detected":    len(drifted_features) > 0,
            "drift_score":       round(drift_score, 4),
            "drifted_features":  drifted_features,
            "per_feature":       per_feature,
            "alert_level":       alert_level,
            "window_hours":      window_hours,
            "reference_rows":    len(ref),
            "current_rows":      len(cur),
            "computed_at":       datetime.now(timezone.utc).isoformat(),
            "method":            "ks_test_psi",
            "report_json":       json.dumps(per_feature),
        }

    @staticmethod
    def _compute_psi(
        reference: np.ndarray,
        current: np.ndarray,
        buckets: int = 10,
    ) -> float:
        """
        Compute Population Stability Index (PSI).
        PSI < 0.1: No significant change
        PSI 0.1-0.2: Moderate change
        PSI > 0.2: Significant change
        """
        min_val = min(reference.min(), current.min())
        max_val = max(reference.max(), current.max())

        if max_val == min_val:
            return 0.0

        bins = np.linspace(min_val, max_val, buckets + 1)

        ref_counts = np.histogram(reference, bins=bins)[0]
        cur_counts = np.histogram(current, bins=bins)[0]

        # Add small epsilon to avoid log(0)
        ref_pct = (ref_counts + 1e-6) / (len(reference) + 1e-6 * buckets)
        cur_pct = (cur_counts + 1e-6) / (len(current) + 1e-6 * buckets)

        psi = float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))
        return max(0.0, psi)

    @staticmethod
    def _compute_alert_level(drift_score: float) -> str:
        if drift_score >= DRIFT_SCORE_CRITICAL:
            return "critical"
        if drift_score >= DRIFT_SCORE_WARNING:
            return "warning"
        return "normal"

    @staticmethod
    def _empty_report(chiller_id: str | None, reason: str) -> dict[str, Any]:
        return {
            "chiller_id":       chiller_id,
            "drift_detected":   False,
            "drift_score":      0.0,
            "drifted_features": [],
            "per_feature":      {},
            "alert_level":      "normal",
            "computed_at":      datetime.now(timezone.utc).isoformat(),
            "method":           "none",
            "reason":           reason,
            "report_json":      "{}",
        }

    @staticmethod
    def _check_evidently() -> bool:
        try:
            import evidently
            return True
        except ImportError:
            logger.info("Evidently AI not installed. Using statistical fallback (KS test + PSI).")
            return False


# ── Singleton ─────────────────────────────────────────────────────────────────
_drift_service: DriftService | None = None


def get_drift_service() -> DriftService:
    global _drift_service
    if _drift_service is None:
        _drift_service = DriftService()
    return _drift_service
