"""
ARIA Ops Copilot — Context Aggregator Service (V4)
===================================================
Consolidates all relevant context for a given chiller event:
  1. Latest sensor readings from ARIA Core (TimescaleDB)
  2. Recent anomaly history for the chiller
  3. Forecast state (is the chiller trending toward a threshold?)
  4. Asset metadata (criticality, location, last maintenance)
  5. Similar past incidents (pattern matching)
  6. Relevant document chunks from the RAG knowledge base (pgvector)

The output is a structured OperationalContext object that feeds the
Decision Engine and LLM Orchestrator.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import text

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Asset Metadata Registry (static for MVP — would be DB-backed in production)
# ---------------------------------------------------------------------------
ASSET_REGISTRY: Dict[str, Dict[str, Any]] = {
    "CHILLER-01": {
        "criticality": "critical",
        "location": "Machine Room A",
        "capacity_tr": 400,
        "refrigerant": "NH3",
        "last_maintenance": "2026-01-15",
        "maintenance_interval_days": 90,
        "age_years": 7,
        "notes": "Primary chiller. Serves cold storage zones 1-4."
    },
    "CHILLER-02": {
        "criticality": "high",
        "location": "Machine Room A",
        "capacity_tr": 400,
        "refrigerant": "NH3",
        "last_maintenance": "2026-02-01",
        "maintenance_interval_days": 90,
        "age_years": 5,
        "notes": "Secondary chiller. Backup for CHILLER-01."
    },
    "CHILLER-03": {
        "criticality": "medium",
        "location": "Machine Room B",
        "capacity_tr": 250,
        "refrigerant": "NH3",
        "last_maintenance": "2026-01-28",
        "maintenance_interval_days": 90,
        "age_years": 3,
        "notes": "Serves processing area. Lower criticality."
    },
}

# Criticality multipliers for risk scoring
CRITICALITY_MULTIPLIER = {
    "critical": 1.5,
    "high": 1.2,
    "medium": 1.0,
    "low": 0.7,
}


# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------
class SensorSnapshot:
    """Latest sensor readings for a chiller."""
    def __init__(self, data: Dict[str, Any]):
        self.chiller_id: str = data.get("chiller_id", "")
        self.timestamp: Optional[datetime] = data.get("timestamp")
        self.suction_pressure_bar: Optional[float] = data.get("suction_pressure_bar")
        self.discharge_pressure_bar: Optional[float] = data.get("discharge_pressure_bar")
        self.suction_temp_c: Optional[float] = data.get("suction_temp_c")
        self.discharge_temp_c: Optional[float] = data.get("discharge_temp_c")
        self.evaporator_temp_c: Optional[float] = data.get("evaporator_temp_c")
        self.condenser_temp_c: Optional[float] = data.get("condenser_temp_c")
        self.compressor_current_a: Optional[float] = data.get("compressor_current_a")
        self.oil_pressure_bar: Optional[float] = data.get("oil_pressure_bar")
        self.anomaly_score: Optional[float] = data.get("anomaly_score")
        self.is_anomaly: bool = data.get("is_anomaly", False)
        self.fault_type: Optional[str] = data.get("fault_type")

    @property
    def compression_ratio(self) -> Optional[float]:
        if self.suction_pressure_bar and self.discharge_pressure_bar and self.suction_pressure_bar > 0:
            return round(self.discharge_pressure_bar / self.suction_pressure_bar, 3)
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chiller_id": self.chiller_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "suction_pressure_bar": self.suction_pressure_bar,
            "discharge_pressure_bar": self.discharge_pressure_bar,
            "suction_temp_c": self.suction_temp_c,
            "discharge_temp_c": self.discharge_temp_c,
            "evaporator_temp_c": self.evaporator_temp_c,
            "condenser_temp_c": self.condenser_temp_c,
            "compressor_current_a": self.compressor_current_a,
            "oil_pressure_bar": self.oil_pressure_bar,
            "anomaly_score": self.anomaly_score,
            "is_anomaly": self.is_anomaly,
            "fault_type": self.fault_type,
            "compression_ratio": self.compression_ratio,
        }


class AnomalyHistoryItem:
    """A past anomaly event for context."""
    def __init__(self, data: Dict[str, Any]):
        self.timestamp: Optional[datetime] = data.get("timestamp")
        self.fault_type: Optional[str] = data.get("fault_type")
        self.anomaly_score: Optional[float] = data.get("anomaly_score")
        self.severity: str = data.get("severity", "medium")


class OperationalContext:
    """
    Full aggregated context for a chiller event.
    This is the primary input to the Decision Engine and LLM Orchestrator.
    """
    def __init__(
        self,
        chiller_id: str,
        current_snapshot: Optional[SensorSnapshot],
        asset_metadata: Dict[str, Any],
        anomaly_history_24h: List[AnomalyHistoryItem],
        similar_past_incidents: List[Dict[str, Any]],
        rag_documents: List[Dict[str, Any]],
        forecast_context: Optional[Dict[str, Any]],
    ):
        self.chiller_id = chiller_id
        self.current_snapshot = current_snapshot
        self.asset_metadata = asset_metadata
        self.anomaly_history_24h = anomaly_history_24h
        self.similar_past_incidents = similar_past_incidents
        self.rag_documents = rag_documents
        self.forecast_context = forecast_context
        self.aggregated_at = datetime.utcnow()

    @property
    def criticality_multiplier(self) -> float:
        criticality = self.asset_metadata.get("criticality", "medium")
        return CRITICALITY_MULTIPLIER.get(criticality, 1.0)

    @property
    def anomaly_frequency_24h(self) -> int:
        return len(self.anomaly_history_24h)

    @property
    def is_recurring_fault(self) -> bool:
        """True if the same fault type appeared in the last 24h more than once."""
        if not self.current_snapshot or not self.current_snapshot.fault_type:
            return False
        fault_type = self.current_snapshot.fault_type
        count = sum(1 for h in self.anomaly_history_24h if h.fault_type == fault_type)
        return count >= 2

    def to_context_summary(self) -> str:
        """
        Generates a structured text summary for LLM grounding.
        Ensures the LLM has all necessary context without hallucination.
        """
        lines = [
            f"=== OPERATIONAL CONTEXT: {self.chiller_id} ===",
            f"Generated at: {self.aggregated_at.isoformat()}",
            "",
            "--- ASSET METADATA ---",
            f"Criticality: {self.asset_metadata.get('criticality', 'unknown').upper()}",
            f"Location: {self.asset_metadata.get('location', 'unknown')}",
            f"Capacity: {self.asset_metadata.get('capacity_tr', 'N/A')} TR",
            f"Refrigerant: {self.asset_metadata.get('refrigerant', 'N/A')}",
            f"Age: {self.asset_metadata.get('age_years', 'N/A')} years",
            f"Last Maintenance: {self.asset_metadata.get('last_maintenance', 'unknown')}",
            f"Notes: {self.asset_metadata.get('notes', '')}",
            "",
        ]

        if self.current_snapshot:
            snap = self.current_snapshot
            lines += [
                "--- CURRENT SENSOR READINGS ---",
                f"Anomaly Score: {snap.anomaly_score:.4f}" if snap.anomaly_score else "Anomaly Score: N/A",
                f"Fault Type Detected: {snap.fault_type or 'None'}",
                f"Suction Pressure: {snap.suction_pressure_bar:.2f} bar" if snap.suction_pressure_bar else "Suction Pressure: N/A",
                f"Discharge Pressure: {snap.discharge_pressure_bar:.2f} bar" if snap.discharge_pressure_bar else "Discharge Pressure: N/A",
                f"Compression Ratio: {snap.compression_ratio:.3f}" if snap.compression_ratio else "Compression Ratio: N/A",
                f"Suction Temp: {snap.suction_temp_c:.1f}°C" if snap.suction_temp_c else "Suction Temp: N/A",
                f"Discharge Temp: {snap.discharge_temp_c:.1f}°C" if snap.discharge_temp_c else "Discharge Temp: N/A",
                f"Evaporator Temp: {snap.evaporator_temp_c:.1f}°C" if snap.evaporator_temp_c else "Evaporator Temp: N/A",
                f"Condenser Temp: {snap.condenser_temp_c:.1f}°C" if snap.condenser_temp_c else "Condenser Temp: N/A",
                f"Compressor Current: {snap.compressor_current_a:.1f} A" if snap.compressor_current_a else "Compressor Current: N/A",
                f"Oil Pressure: {snap.oil_pressure_bar:.2f} bar" if snap.oil_pressure_bar else "Oil Pressure: N/A",
                "",
            ]

        lines += [
            "--- ANOMALY HISTORY (LAST 24H) ---",
            f"Total anomalies in last 24h: {self.anomaly_frequency_24h}",
            f"Recurring fault pattern: {'YES' if self.is_recurring_fault else 'No'}",
        ]
        for h in self.anomaly_history_24h[:5]:
            ts = h.timestamp.strftime("%H:%M") if h.timestamp else "N/A"
            lines.append(f"  [{ts}] {h.fault_type or 'unknown'} (score: {h.anomaly_score:.3f})" if h.anomaly_score else f"  [{ts}] {h.fault_type or 'unknown'}")
        lines.append("")

        if self.forecast_context:
            lines += [
                "--- FORECAST CONTEXT ---",
                f"Forecast available: YES",
                f"TTF estimate: {self.forecast_context.get('ttf_hours', 'N/A')} hours",
                f"Trend: {self.forecast_context.get('trend', 'N/A')}",
                "",
            ]

        if self.rag_documents:
            lines += ["--- RELEVANT TECHNICAL DOCUMENTS ---"]
            for doc in self.rag_documents[:3]:
                lines.append(f"[{doc.get('document_name', 'Unknown')}] {doc.get('chunk_text', '')[:200]}...")
            lines.append("")

        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Context Aggregator Service
# ---------------------------------------------------------------------------
class ContextAggregatorService:
    """
    Aggregates all relevant operational context for a chiller event.
    Designed to be called before the Decision Engine and LLM Orchestrator.
    """

    def __init__(self, db: Session, rag_service=None):
        self.db = db
        self.rag_service = rag_service  # Optional: V3 RAG service for document retrieval

    def aggregate(
        self,
        chiller_id: str,
        fault_type: Optional[str] = None,
        signal_snapshot: Optional[Dict[str, Any]] = None,
    ) -> OperationalContext:
        """
        Main entry point. Aggregates all context for a given chiller and fault.
        """
        logger.info(f"Aggregating context for chiller={chiller_id}, fault={fault_type}")

        # 1. Asset metadata
        asset_metadata = self._get_asset_metadata(chiller_id)

        # 2. Current sensor snapshot (from DB or provided)
        current_snapshot = None
        if signal_snapshot:
            current_snapshot = SensorSnapshot(signal_snapshot)
        else:
            current_snapshot = self._get_latest_snapshot(chiller_id)

        # 3. Anomaly history (last 24h)
        anomaly_history = self._get_anomaly_history(chiller_id, hours=24)

        # 4. Similar past incidents
        similar_incidents = self._get_similar_incidents(chiller_id, fault_type)

        # 5. RAG document retrieval
        rag_docs = []
        if self.rag_service and fault_type:
            try:
                query = f"NH3 chiller {fault_type} diagnosis and corrective action"
                rag_docs = self.rag_service.retrieve_documents(query, k=4)
            except Exception as e:
                logger.warning(f"RAG retrieval failed: {e}")

        # 6. Forecast context
        forecast_context = self._get_forecast_context(chiller_id)

        return OperationalContext(
            chiller_id=chiller_id,
            current_snapshot=current_snapshot,
            asset_metadata=asset_metadata,
            anomaly_history_24h=anomaly_history,
            similar_past_incidents=similar_incidents,
            rag_documents=rag_docs,
            forecast_context=forecast_context,
        )

    def _get_asset_metadata(self, chiller_id: str) -> Dict[str, Any]:
        """Returns asset metadata from the registry."""
        return ASSET_REGISTRY.get(chiller_id, {
            "criticality": "medium",
            "location": "Unknown",
            "capacity_tr": None,
            "refrigerant": "NH3",
            "last_maintenance": None,
            "maintenance_interval_days": 90,
            "age_years": None,
            "notes": "",
        })

    def _get_latest_snapshot(self, chiller_id: str) -> Optional[SensorSnapshot]:
        """Fetches the latest sensor reading for the chiller from TimescaleDB."""
        try:
            result = self.db.execute(
                text("""
                    SELECT
                        chiller_id, timestamp,
                        suction_pressure_bar, discharge_pressure_bar,
                        suction_temp_c, discharge_temp_c,
                        evaporator_temp_c, condenser_temp_c,
                        compressor_current_a, oil_pressure_bar,
                        anomaly_score, is_anomaly, fault_type
                    FROM sensor_readings
                    WHERE chiller_id = :chiller_id
                    ORDER BY timestamp DESC
                    LIMIT 1
                """),
                {"chiller_id": chiller_id}
            ).fetchone()

            if result:
                return SensorSnapshot(dict(result._mapping))
        except Exception as e:
            logger.warning(f"Could not fetch latest snapshot for {chiller_id}: {e}")
        return None

    def _get_anomaly_history(self, chiller_id: str, hours: int = 24) -> List[AnomalyHistoryItem]:
        """Fetches recent anomaly events for the chiller."""
        try:
            results = self.db.execute(
                text("""
                    SELECT timestamp, fault_type, anomaly_score
                    FROM sensor_readings
                    WHERE chiller_id = :chiller_id
                      AND is_anomaly = TRUE
                      AND timestamp >= NOW() - INTERVAL ':hours hours'
                    ORDER BY timestamp DESC
                    LIMIT 50
                """),
                {"chiller_id": chiller_id, "hours": hours}
            ).fetchall()

            return [AnomalyHistoryItem(dict(r._mapping)) for r in results]
        except Exception as e:
            logger.warning(f"Could not fetch anomaly history for {chiller_id}: {e}")
            return []

    def _get_similar_incidents(
        self, chiller_id: str, fault_type: Optional[str], limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Fetches past resolved events with the same fault type for pattern matching."""
        if not fault_type:
            return []
        try:
            results = self.db.execute(
                text("""
                    SELECT id, chiller_id, fault_type, severity, status,
                           top_hypothesis, created_at, resolved_at
                    FROM copilot_events
                    WHERE fault_type = :fault_type
                      AND status = 'resolved'
                    ORDER BY created_at DESC
                    LIMIT :limit
                """),
                {"fault_type": fault_type, "limit": limit}
            ).fetchall()

            return [dict(r._mapping) for r in results]
        except Exception as e:
            logger.warning(f"Could not fetch similar incidents: {e}")
            return []

    def _get_forecast_context(self, chiller_id: str) -> Optional[Dict[str, Any]]:
        """Fetches the latest forecast context for the chiller (TTF estimate)."""
        try:
            result = self.db.execute(
                text("""
                    SELECT ttf_hours, trend_direction, forecast_horizon_h
                    FROM forecast_results
                    WHERE chiller_id = :chiller_id
                    ORDER BY created_at DESC
                    LIMIT 1
                """),
                {"chiller_id": chiller_id}
            ).fetchone()

            if result:
                return dict(result._mapping)
        except Exception as e:
            logger.debug(f"No forecast data available for {chiller_id}: {e}")
        return None
