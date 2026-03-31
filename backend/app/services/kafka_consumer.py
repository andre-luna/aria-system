"""
ARIA V3 — Kafka Consumer Service
=================================
Asynchronous background consumer that reads from the `sensor_readings` topic,
runs ML inference, persists results to TimescaleDB and re-publishes anomaly
events to the `anomaly_events` topic.

Design:
  - Runs as a background asyncio task started during FastAPI lifespan.
  - Uses confluent-kafka in a thread pool executor to avoid blocking the event loop.
  - Applies the same InferenceService used by the REST endpoint for consistency.
"""

import asyncio
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Optional

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer

logger = logging.getLogger(__name__)

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
SENSOR_READINGS_TOPIC = "sensor_readings"
ANOMALY_EVENTS_TOPIC = "anomaly_events"
CONSUMER_GROUP_ID = "aria-backend-inference"


def _build_consumer() -> Consumer:
    return Consumer(
        {
            "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
            "group.id": CONSUMER_GROUP_ID,
            "auto.offset.reset": "latest",       # Only process new messages
            "enable.auto.commit": False,          # Manual commit for at-least-once
            "max.poll.interval.ms": 300_000,
            "session.timeout.ms": 45_000,
        }
    )


def _build_producer() -> Producer:
    return Producer(
        {
            "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
            "client.id": "aria-backend-anomaly-publisher",
            "acks": "1",
        }
    )


class KafkaConsumerService:
    """
    Wraps a Kafka consumer + producer pair.
    Intended to be started as a background task via asyncio.
    """

    def __init__(self):
        self._consumer: Optional[Consumer] = None
        self._producer: Optional[Producer] = None
        self._running = False
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="kafka-consumer")

    # ── Lifecycle ────────────────────────────────────────────────────────────

    async def start(self) -> None:
        """Subscribe to topics and start the background polling loop."""
        self._consumer = _build_consumer()
        self._producer = _build_producer()
        self._consumer.subscribe([SENSOR_READINGS_TOPIC])
        self._running = True
        logger.info(
            f"KafkaConsumerService started — group={CONSUMER_GROUP_ID}, "
            f"topic={SENSOR_READINGS_TOPIC}"
        )
        asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        """Gracefully stop the consumer."""
        self._running = False
        if self._consumer:
            await asyncio.get_event_loop().run_in_executor(
                self._executor, self._consumer.close
            )
        if self._producer:
            await asyncio.get_event_loop().run_in_executor(
                self._executor, lambda: self._producer.flush(5)
            )
        logger.info("KafkaConsumerService stopped.")

    # ── Polling Loop ─────────────────────────────────────────────────────────

    async def _poll_loop(self) -> None:
        loop = asyncio.get_event_loop()
        while self._running:
            try:
                msg = await loop.run_in_executor(
                    self._executor,
                    lambda: self._consumer.poll(timeout=1.0),
                )
                if msg is None:
                    continue
                if msg.error():
                    self._handle_error(msg.error())
                    continue

                await self._process_message(msg)
                # Commit offset after successful processing (at-least-once)
                self._consumer.commit(asynchronous=True)

            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception(f"Unexpected error in Kafka poll loop: {exc}")
                await asyncio.sleep(2)  # Back-off before retrying

    def _handle_error(self, error: KafkaError) -> None:
        if error.code() == KafkaError._PARTITION_EOF:
            logger.debug("Reached end of partition — waiting for new messages.")
        else:
            raise KafkaException(error)

    # ── Message Processing ───────────────────────────────────────────────────

    async def _process_message(self, msg) -> None:
        """
        Deserialise a sensor reading, run inference and persist to DB.
        Anomalies are re-published to the anomaly_events topic.
        """
        try:
            payload = json.loads(msg.value().decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.error(f"Failed to decode Kafka message: {exc}")
            return

        chiller_id = payload.get("chiller_id", "unknown")
        logger.debug(f"Processing reading from {chiller_id}")

        # Lazy import to avoid circular dependencies at module load time
        from backend.app.services.inference import get_inference_service
        from backend.app.core.database import get_db_session

        try:
            inference_svc = get_inference_service()
            result = inference_svc.predict(payload)

            # Persist to TimescaleDB
            async with get_db_session() as session:
                await self._persist_reading(session, payload, result)

            # Publish anomaly event if detected
            if result.get("is_anomaly"):
                self._publish_anomaly_event(chiller_id, payload, result)

        except Exception as exc:
            logger.exception(f"Error processing reading for {chiller_id}: {exc}")

    async def _persist_reading(self, session, payload: dict, result: dict) -> None:
        """Insert sensor reading + anomaly score into TimescaleDB."""
        from sqlalchemy import text

        query = text(
            """
            INSERT INTO sensor_readings (
                time, chiller_id, suction_pressure_bar, discharge_pressure_bar,
                suction_temp_c, discharge_temp_c, compressor_current_a,
                condenser_water_in_temp_c, condenser_water_out_temp_c,
                evaporator_water_in_temp_c, evaporator_water_out_temp_c,
                anomaly_score, is_anomaly, fault_type, source
            ) VALUES (
                :time, :chiller_id, :suction_pressure_bar, :discharge_pressure_bar,
                :suction_temp_c, :discharge_temp_c, :compressor_current_a,
                :condenser_water_in_temp_c, :condenser_water_out_temp_c,
                :evaporator_water_in_temp_c, :evaporator_water_out_temp_c,
                :anomaly_score, :is_anomaly, :fault_type, 'kafka'
            )
            ON CONFLICT DO NOTHING
            """
        )
        await session.execute(
            query,
            {
                **payload,
                "time": payload.get("timestamp", datetime.now(timezone.utc).isoformat()),
                "anomaly_score": result.get("anomaly_score", 0.0),
                "is_anomaly": result.get("is_anomaly", False),
                "fault_type": result.get("fault_type"),
            },
        )
        await session.commit()

    def _publish_anomaly_event(
        self, chiller_id: str, payload: dict, result: dict
    ) -> None:
        """Publish an anomaly alert to the anomaly_events topic."""
        event = {
            "chiller_id": chiller_id,
            "timestamp": payload.get("timestamp"),
            "anomaly_score": result.get("anomaly_score"),
            "fault_type": result.get("fault_type"),
            "confidence": result.get("confidence"),
            "sensor_snapshot": {
                k: payload.get(k)
                for k in [
                    "suction_pressure_bar",
                    "discharge_pressure_bar",
                    "suction_temp_c",
                    "discharge_temp_c",
                    "compressor_current_a",
                ]
            },
            "published_at": datetime.now(timezone.utc).isoformat(),
        }
        self._producer.produce(
            topic=ANOMALY_EVENTS_TOPIC,
            key=chiller_id.encode("utf-8"),
            value=json.dumps(event).encode("utf-8"),
        )
        self._producer.poll(0)
        logger.warning(
            f"Anomaly event published: chiller={chiller_id}, "
            f"score={result.get('anomaly_score', 0):.3f}, "
            f"fault={result.get('fault_type', 'unknown')}"
        )


# ── Singleton ─────────────────────────────────────────────────────────────────

_consumer_service: Optional[KafkaConsumerService] = None


def get_kafka_consumer_service() -> KafkaConsumerService:
    global _consumer_service
    if _consumer_service is None:
        _consumer_service = KafkaConsumerService()
    return _consumer_service
