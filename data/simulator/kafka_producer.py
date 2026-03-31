"""
ARIA V3 — Kafka Producer for Chiller Sensor Data
=================================================
Publishes real-time sensor readings to the `sensor_readings` Kafka topic.
Each message is a JSON-serialized SensorReading with thermodynamic validation.

Topic layout:
  - sensor_readings   : raw telemetry (key = chiller_id)
  - anomaly_events    : anomaly alerts emitted by the backend consumer
  - retraining_signals: trigger events for the Airflow retraining DAG
"""

import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Optional

from confluent_kafka import Producer
from confluent_kafka.admin import AdminClient, NewTopic

logger = logging.getLogger(__name__)

# ── Kafka Configuration ──────────────────────────────────────────────────────

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
SENSOR_READINGS_TOPIC = "sensor_readings"
ANOMALY_EVENTS_TOPIC = "anomaly_events"
RETRAINING_SIGNALS_TOPIC = "retraining_signals"

TOPIC_CONFIGS = [
    NewTopic(SENSOR_READINGS_TOPIC, num_partitions=3, replication_factor=1),
    NewTopic(ANOMALY_EVENTS_TOPIC, num_partitions=1, replication_factor=1),
    NewTopic(RETRAINING_SIGNALS_TOPIC, num_partitions=1, replication_factor=1),
]


def get_producer() -> Producer:
    """Create and return a configured Kafka Producer."""
    conf = {
        "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
        "client.id": "aria-chiller-simulator",
        "acks": "all",                    # Wait for all replicas to acknowledge
        "retries": 5,
        "retry.backoff.ms": 500,
        "compression.type": "snappy",     # Efficient compression for JSON payloads
        "batch.size": 16384,
        "linger.ms": 10,                  # Small batching window for low latency
    }
    return Producer(conf)


def ensure_topics_exist(bootstrap_servers: str = KAFKA_BOOTSTRAP_SERVERS) -> None:
    """Create required Kafka topics if they do not already exist."""
    admin = AdminClient({"bootstrap.servers": bootstrap_servers})
    existing = set(admin.list_topics(timeout=10).topics.keys())
    to_create = [t for t in TOPIC_CONFIGS if t.topic not in existing]

    if not to_create:
        logger.info("All Kafka topics already exist.")
        return

    futures = admin.create_topics(to_create)
    for topic, future in futures.items():
        try:
            future.result()
            logger.info(f"Created Kafka topic: {topic}")
        except Exception as exc:
            logger.warning(f"Could not create topic {topic}: {exc}")


def delivery_report(err, msg) -> None:
    """Callback invoked by the producer on message delivery."""
    if err:
        logger.error(f"Message delivery failed for {msg.topic()}: {err}")
    else:
        logger.debug(
            f"Delivered to {msg.topic()} [partition {msg.partition()}] "
            f"@ offset {msg.offset()}"
        )


class ChillerKafkaProducer:
    """
    High-level producer that serialises ChillerSimulator readings
    and publishes them to the `sensor_readings` topic.
    """

    def __init__(self, bootstrap_servers: Optional[str] = None):
        self.bootstrap_servers = bootstrap_servers or KAFKA_BOOTSTRAP_SERVERS
        self.producer = get_producer()
        ensure_topics_exist(self.bootstrap_servers)
        logger.info(
            f"ChillerKafkaProducer initialised → {self.bootstrap_servers}"
        )

    def publish_reading(self, reading: dict) -> None:
        """
        Publish a single sensor reading to the `sensor_readings` topic.

        The chiller_id is used as the Kafka message key so that all readings
        from the same chiller land on the same partition (ordering guarantee).
        """
        chiller_id = reading.get("chiller_id", "unknown")
        payload = json.dumps(
            {**reading, "published_at": datetime.now(timezone.utc).isoformat()},
            default=str,
        ).encode("utf-8")

        self.producer.produce(
            topic=SENSOR_READINGS_TOPIC,
            key=str(chiller_id).encode("utf-8"),
            value=payload,
            callback=delivery_report,
        )
        # Poll to trigger delivery callbacks without blocking
        self.producer.poll(0)

    def publish_anomaly_event(self, anomaly: dict) -> None:
        """Publish an anomaly alert to the `anomaly_events` topic."""
        payload = json.dumps(
            {**anomaly, "published_at": datetime.now(timezone.utc).isoformat()},
            default=str,
        ).encode("utf-8")
        self.producer.produce(
            topic=ANOMALY_EVENTS_TOPIC,
            key=str(anomaly.get("chiller_id", "unknown")).encode("utf-8"),
            value=payload,
            callback=delivery_report,
        )
        self.producer.poll(0)

    def publish_retraining_signal(self, reason: str, drift_score: float) -> None:
        """Publish a retraining trigger signal to the `retraining_signals` topic."""
        payload = json.dumps(
            {
                "reason": reason,
                "drift_score": drift_score,
                "triggered_at": datetime.now(timezone.utc).isoformat(),
            }
        ).encode("utf-8")
        self.producer.produce(
            topic=RETRAINING_SIGNALS_TOPIC,
            value=payload,
            callback=delivery_report,
        )
        self.producer.flush()
        logger.warning(
            f"Retraining signal published: reason={reason}, drift_score={drift_score:.4f}"
        )

    def flush(self, timeout: float = 10.0) -> None:
        """Flush all pending messages."""
        remaining = self.producer.flush(timeout)
        if remaining > 0:
            logger.warning(f"{remaining} messages were not delivered within timeout.")

    def __del__(self):
        try:
            self.flush()
        except Exception:
            pass


# ── Standalone streaming mode ─────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    import sys

    # Import the chiller simulator (same package)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from data.simulator.chiller_simulator import ChillerSimulator

    parser = argparse.ArgumentParser(description="ARIA Kafka Producer — Chiller Simulator")
    parser.add_argument("--bootstrap-servers", default=KAFKA_BOOTSTRAP_SERVERS)
    parser.add_argument("--interval", type=float, default=5.0, help="Seconds between readings")
    parser.add_argument("--fault-probability", type=float, default=0.02)
    parser.add_argument("--num-chillers", type=int, default=3)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    simulators = [
        ChillerSimulator(chiller_id=f"CHILLER-{i+1:02d}", fault_probability=args.fault_probability)
        for i in range(args.num_chillers)
    ]
    producer = ChillerKafkaProducer(bootstrap_servers=args.bootstrap_servers)

    logger.info(
        f"Streaming {args.num_chillers} chillers to Kafka every {args.interval}s …"
    )

    try:
        while True:
            for sim in simulators:
                reading = sim.generate_reading()
                producer.publish_reading(reading)
                logger.info(
                    f"[{reading['chiller_id']}] "
                    f"T_suction={reading.get('suction_temp_c', 0):.1f}°C  "
                    f"P_discharge={reading.get('discharge_pressure_bar', 0):.2f} bar  "
                    f"fault={reading.get('active_fault', 'none')}"
                )
            time.sleep(args.interval)
    except KeyboardInterrupt:
        logger.info("Shutting down producer …")
        producer.flush()
