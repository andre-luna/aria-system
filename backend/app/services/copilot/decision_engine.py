"""
ARIA Ops Copilot — Decision Engine (V4)
========================================
Implements two core services:

1. RiskPrioritizationService
   - Calculates priority_score, urgency_score, impact_score
   - Determines handling_tier ('monitor' | 'investigate' | 'act_now' | 'escalate')
   - Uses a rule-based engine grounded in industrial refrigeration domain knowledge

2. CausalInsightService
   - Generates probable fault hypotheses with confidence scores
   - Identifies supporting evidence from sensor deviations
   - Flags missing data that would improve diagnosis

Both services are deterministic (rule-based) and do NOT call LLMs.
LLM-assisted explanation is handled separately by the LLM Orchestrator.
This separation ensures reliability even when LLMs are unavailable.
"""

import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Tuple

from app.services.copilot.context_aggregator import OperationalContext, SensorSnapshot

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Domain Knowledge: Fault Signatures for NH3 Chillers
# ---------------------------------------------------------------------------
# Each fault type is defined by its sensor deviation pattern.
# Values are (min_deviation_factor, description_of_deviation).
# A deviation factor of 1.0 means "at or above normal max".
# These thresholds are based on standard NH3 refrigeration diagnostics.

FAULT_SIGNATURES: Dict[str, Dict[str, Any]] = {
    "refrigerant_leak": {
        "description": "Loss of refrigerant charge causing low suction pressure and reduced capacity.",
        "primary_indicators": {
            "suction_pressure_bar": ("low", 1.5),    # Below 1.5 bar
            "evaporator_temp_c": ("high", -2.0),     # Above -2°C (warmer than expected)
        },
        "secondary_indicators": {
            "compressor_current_a": ("low", 0.85),   # Current drops with less load
            "discharge_pressure_bar": ("low", 12.0), # Lower discharge too
        },
        "base_severity": "high",
        "urgency_factor": 0.9,  # High urgency — safety risk
    },
    "condenser_fouling": {
        "description": "Scale or biofilm buildup on condenser tubes reducing heat transfer efficiency.",
        "primary_indicators": {
            "discharge_pressure_bar": ("high", 16.0),  # Above 16 bar
            "condenser_temp_c": ("high", 38.0),        # Above 38°C
        },
        "secondary_indicators": {
            "compression_ratio": ("high", 5.5),        # High compression ratio
            "compressor_current_a": ("high", 1.15),    # Higher current due to more work
        },
        "base_severity": "medium",
        "urgency_factor": 0.5,  # Gradual degradation — less urgent
    },
    "bearing_wear": {
        "description": "Mechanical wear in compressor bearings causing vibration and current anomalies.",
        "primary_indicators": {
            "compressor_current_a": ("high", 1.2),  # 20% above nominal
            "oil_pressure_bar": ("low", 2.5),       # Oil pressure drops with bearing wear
        },
        "secondary_indicators": {
            "discharge_temp_c": ("high", 95.0),     # Higher discharge temp
        },
        "base_severity": "high",
        "urgency_factor": 0.75,
    },
    "high_discharge_pressure": {
        "description": "Elevated discharge pressure — could indicate condenser issues, overcharge, or non-condensables.",
        "primary_indicators": {
            "discharge_pressure_bar": ("high", 18.0),
        },
        "secondary_indicators": {},
        "base_severity": "medium",
        "urgency_factor": 0.6,
    },
    "low_suction_pressure": {
        "description": "Low suction pressure — could indicate refrigerant loss, expansion valve issue, or evaporator frosting.",
        "primary_indicators": {
            "suction_pressure_bar": ("low", 1.2),
        },
        "secondary_indicators": {},
        "base_severity": "medium",
        "urgency_factor": 0.65,
    },
    "unknown": {
        "description": "Anomaly detected but fault type not classified. Requires manual investigation.",
        "primary_indicators": {},
        "secondary_indicators": {},
        "base_severity": "medium",
        "urgency_factor": 0.4,
    },
}

SEVERITY_SCORE_MAP = {"low": 0.2, "medium": 0.5, "high": 0.8, "critical": 1.0}
HANDLING_TIER_THRESHOLDS = {
    "escalate": 0.85,
    "act_now": 0.65,
    "investigate": 0.40,
    "monitor": 0.0,
}


# ---------------------------------------------------------------------------
# Result Data Classes
# ---------------------------------------------------------------------------
@dataclass
class PriorityResult:
    priority_score: float
    urgency_score: float
    impact_score: float
    handling_tier: str
    severity: str
    score_breakdown: Dict[str, float] = field(default_factory=dict)


@dataclass
class Hypothesis:
    fault_type: str
    description: str
    confidence: float
    supporting_evidence: List[str]
    missing_data: List[str]


@dataclass
class CausalInsightResult:
    top_hypothesis: Hypothesis
    alternative_hypotheses: List[Hypothesis]
    all_hypotheses: List[Hypothesis]


# ---------------------------------------------------------------------------
# Risk Prioritization Service
# ---------------------------------------------------------------------------
class RiskPrioritizationService:
    """
    Deterministic rule-based risk scoring for NH3 chiller events.
    Produces priority, urgency, and impact scores on a [0, 1] scale.
    """

    def calculate(self, context: OperationalContext, fault_type: Optional[str] = None) -> PriorityResult:
        """
        Calculates risk scores based on:
          - Anomaly score from the ML model
          - Fault type severity and urgency factor
          - Asset criticality multiplier
          - Anomaly frequency in the last 24h (recurrence penalty)
          - Forecast context (TTF proximity)
        """
        snap = context.current_snapshot
        fault_key = fault_type or (snap.fault_type if snap else "unknown") or "unknown"
        fault_sig = FAULT_SIGNATURES.get(fault_key, FAULT_SIGNATURES["unknown"])

        # --- Base anomaly score (from ML model) ---
        ml_score = (snap.anomaly_score or 0.5) if snap else 0.5

        # --- Severity score ---
        base_severity = fault_sig["base_severity"]
        severity_score = SEVERITY_SCORE_MAP.get(base_severity, 0.5)

        # --- Urgency score ---
        urgency_factor = fault_sig["urgency_factor"]
        recurrence_bonus = min(0.2, context.anomaly_frequency_24h * 0.04)
        urgency_score = min(1.0, (ml_score * 0.4 + urgency_factor * 0.5 + recurrence_bonus * 0.1))

        # --- Impact score (asset criticality + capacity) ---
        criticality_mult = context.criticality_multiplier
        capacity = context.asset_metadata.get("capacity_tr", 300)
        capacity_factor = min(1.0, capacity / 500.0)
        impact_score = min(1.0, severity_score * criticality_mult * 0.7 + capacity_factor * 0.3)

        # --- Forecast proximity bonus ---
        forecast_bonus = 0.0
        if context.forecast_context:
            ttf = context.forecast_context.get("ttf_hours")
            if ttf is not None:
                if ttf < 4:
                    forecast_bonus = 0.25
                elif ttf < 12:
                    forecast_bonus = 0.15
                elif ttf < 24:
                    forecast_bonus = 0.08

        # --- Composite priority score ---
        priority_score = min(1.0, (
            ml_score * 0.35 +
            urgency_score * 0.30 +
            impact_score * 0.25 +
            forecast_bonus * 0.10
        ))

        # --- Determine handling tier ---
        handling_tier = "monitor"
        for tier, threshold in HANDLING_TIER_THRESHOLDS.items():
            if priority_score >= threshold:
                handling_tier = tier
                break

        # --- Determine final severity label ---
        if priority_score >= 0.85:
            severity = "critical"
        elif priority_score >= 0.65:
            severity = "high"
        elif priority_score >= 0.40:
            severity = "medium"
        else:
            severity = "low"

        return PriorityResult(
            priority_score=round(priority_score, 4),
            urgency_score=round(urgency_score, 4),
            impact_score=round(impact_score, 4),
            handling_tier=handling_tier,
            severity=severity,
            score_breakdown={
                "ml_anomaly_score": round(ml_score, 4),
                "severity_score": round(severity_score, 4),
                "criticality_multiplier": round(criticality_mult, 4),
                "recurrence_bonus": round(recurrence_bonus, 4),
                "forecast_proximity_bonus": round(forecast_bonus, 4),
            }
        )


# ---------------------------------------------------------------------------
# Causal Insight Service
# ---------------------------------------------------------------------------
class CausalInsightService:
    """
    Generates probable fault hypotheses based on sensor deviation patterns.
    Uses domain knowledge (fault signatures) to match observed readings
    against known fault profiles.
    """

    def analyze(self, context: OperationalContext) -> CausalInsightResult:
        """
        Analyzes the current sensor snapshot against all known fault signatures
        and returns ranked hypotheses with supporting evidence.
        """
        snap = context.current_snapshot
        if not snap:
            return self._unknown_result()

        scored_hypotheses = []
        for fault_type, signature in FAULT_SIGNATURES.items():
            if fault_type == "unknown":
                continue
            confidence, evidence, missing = self._score_hypothesis(snap, signature)
            if confidence > 0.0:
                scored_hypotheses.append(Hypothesis(
                    fault_type=fault_type,
                    description=signature["description"],
                    confidence=round(confidence, 3),
                    supporting_evidence=evidence,
                    missing_data=missing,
                ))

        # Sort by confidence descending
        scored_hypotheses.sort(key=lambda h: h.confidence, reverse=True)

        # Boost confidence of the fault type already detected by the ML model
        if snap.fault_type and snap.fault_type != "unknown":
            for h in scored_hypotheses:
                if h.fault_type == snap.fault_type:
                    h.confidence = min(1.0, h.confidence * 1.25)
                    h.supporting_evidence.insert(0, f"ML model classified this event as '{snap.fault_type}' with score {snap.anomaly_score:.3f}")
            scored_hypotheses.sort(key=lambda h: h.confidence, reverse=True)

        if not scored_hypotheses:
            return self._unknown_result()

        return CausalInsightResult(
            top_hypothesis=scored_hypotheses[0],
            alternative_hypotheses=scored_hypotheses[1:3],
            all_hypotheses=scored_hypotheses,
        )

    def _score_hypothesis(
        self,
        snap: SensorSnapshot,
        signature: Dict[str, Any]
    ) -> Tuple[float, List[str], List[str]]:
        """
        Scores a fault hypothesis against current sensor readings.
        Returns (confidence, supporting_evidence, missing_data).
        """
        evidence = []
        missing = []
        matches = 0
        total_indicators = len(signature["primary_indicators"]) + len(signature["secondary_indicators"])

        if total_indicators == 0:
            return 0.0, [], []

        # Check primary indicators (weight: 0.7 each)
        for sensor, (direction, threshold) in signature["primary_indicators"].items():
            value = self._get_sensor_value(snap, sensor)
            if value is None:
                missing.append(f"{sensor} reading unavailable")
                continue
            if direction == "high" and value >= threshold:
                evidence.append(f"{sensor} = {value:.2f} (above threshold {threshold})")
                matches += 0.7
            elif direction == "low" and value <= threshold:
                evidence.append(f"{sensor} = {value:.2f} (below threshold {threshold})")
                matches += 0.7

        # Check secondary indicators (weight: 0.3 each)
        for sensor, (direction, threshold) in signature["secondary_indicators"].items():
            value = self._get_sensor_value(snap, sensor)
            if value is None:
                missing.append(f"{sensor} reading unavailable")
                continue
            if direction == "high" and value >= threshold:
                evidence.append(f"{sensor} = {value:.2f} (corroborating: above {threshold})")
                matches += 0.3
            elif direction == "low" and value <= threshold:
                evidence.append(f"{sensor} = {value:.2f} (corroborating: below {threshold})")
                matches += 0.3

        # Normalize confidence to [0, 1]
        max_possible = len(signature["primary_indicators"]) * 0.7 + len(signature["secondary_indicators"]) * 0.3
        confidence = matches / max_possible if max_possible > 0 else 0.0

        return confidence, evidence, missing

    def _get_sensor_value(self, snap: SensorSnapshot, sensor: str) -> Optional[float]:
        """Retrieves a sensor value from the snapshot, including derived metrics."""
        if sensor == "compression_ratio":
            return snap.compression_ratio
        return getattr(snap, sensor, None)

    def _unknown_result(self) -> CausalInsightResult:
        unknown = Hypothesis(
            fault_type="unknown",
            description=FAULT_SIGNATURES["unknown"]["description"],
            confidence=0.3,
            supporting_evidence=["Anomaly detected but sensor pattern does not match known fault signatures."],
            missing_data=["More sensor data or manual inspection required."],
        )
        return CausalInsightResult(
            top_hypothesis=unknown,
            alternative_hypotheses=[],
            all_hypotheses=[unknown],
        )
