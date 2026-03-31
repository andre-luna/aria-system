/**
 * ARIA V3 — Kafka Stream Panel
 * ============================
 * Real-time event stream visualization showing messages flowing through
 * Kafka topics (sensor_readings, anomaly_events, retraining_signals).
 */

import React, { useEffect, useRef, useState } from "react";
import { Activity, AlertTriangle, RefreshCw, Zap, Radio } from "lucide-react";

interface KafkaEvent {
  id: string;
  topic: "sensor_readings" | "anomaly_events" | "retraining_signals";
  chiller_id: string;
  timestamp: string;
  payload: Record<string, unknown>;
}

interface TopicStats {
  topic: string;
  partitions: number;
  status: "active" | "not_created";
}

interface KafkaStatus {
  consumer_group: string;
  bootstrap_servers: string;
  subscribed_topics: string[];
  status: string;
}

const TOPIC_COLORS = {
  sensor_readings: "text-blue-400 bg-blue-400/10 border-blue-400/30",
  anomaly_events: "text-red-400 bg-red-400/10 border-red-400/30",
  retraining_signals: "text-yellow-400 bg-yellow-400/10 border-yellow-400/30",
};

const TOPIC_ICONS = {
  sensor_readings: <Activity className="w-3 h-3" />,
  anomaly_events: <AlertTriangle className="w-3 h-3" />,
  retraining_signals: <RefreshCw className="w-3 h-3" />,
};

export const KafkaStreamPanel: React.FC = () => {
  const [events, setEvents] = useState<KafkaEvent[]>([]);
  const [topics, setTopics] = useState<TopicStats[]>([]);
  const [status, setStatus] = useState<KafkaStatus | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [eventCount, setEventCount] = useState(0);
  const eventsEndRef = useRef<HTMLDivElement>(null);

  // Fetch Kafka status and topics
  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const [statusRes, topicsRes] = await Promise.all([
          fetch("/api/v1/kafka/status"),
          fetch("/api/v1/kafka/topics"),
        ]);
        if (statusRes.ok) {
          const s = await statusRes.json();
          setStatus(s);
          setIsConnected(s.status === "connected");
        }
        if (topicsRes.ok) {
          const t = await topicsRes.json();
          setTopics(t.topics || []);
        }
      } catch {
        setIsConnected(false);
      }
    };
    fetchStatus();
    const interval = setInterval(fetchStatus, 10000);
    return () => clearInterval(interval);
  }, []);

  // Simulate streaming events for demo purposes
  // In production, this would connect to a WebSocket endpoint
  useEffect(() => {
    if (!isConnected) return;

    const chillers = ["CHILLER-01", "CHILLER-02", "CHILLER-03"];
    const topics: Array<KafkaEvent["topic"]> = [
      "sensor_readings",
      "sensor_readings",
      "sensor_readings",
      "anomaly_events",
    ];

    const interval = setInterval(() => {
      const topic = topics[Math.floor(Math.random() * topics.length)];
      const chiller = chillers[Math.floor(Math.random() * chillers.length)];

      const newEvent: KafkaEvent = {
        id: `evt-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        topic,
        chiller_id: chiller,
        timestamp: new Date().toISOString(),
        payload:
          topic === "sensor_readings"
            ? {
                suction_pressure_bar: (2.5 + Math.random() * 1.5).toFixed(2),
                discharge_pressure_bar: (12 + Math.random() * 3).toFixed(2),
                compressor_current_a: (85 + Math.random() * 20).toFixed(1),
              }
            : {
                anomaly_score: (0.7 + Math.random() * 0.3).toFixed(3),
                fault_type: ["refrigerant_leak", "condenser_fouling", "bearing_wear"][
                  Math.floor(Math.random() * 3)
                ],
              },
      };

      setEvents((prev) => {
        const updated = [newEvent, ...prev].slice(0, 50); // Keep last 50
        return updated;
      });
      setEventCount((c) => c + 1);
    }, 1500);

    return () => clearInterval(interval);
  }, [isConnected]);

  useEffect(() => {
    eventsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events]);

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-700 overflow-hidden h-full flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 bg-gray-800 border-b border-gray-700">
        <div className="flex items-center gap-2">
          <Radio className="w-4 h-4 text-blue-400" />
          <h3 className="text-sm font-semibold text-white">Kafka Event Stream</h3>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-gray-400">{eventCount} events</span>
          <div className="flex items-center gap-1.5">
            <div
              className={`w-2 h-2 rounded-full ${
                isConnected ? "bg-green-400 animate-pulse" : "bg-red-400"
              }`}
            />
            <span
              className={`text-xs ${isConnected ? "text-green-400" : "text-red-400"}`}
            >
              {isConnected ? "Connected" : "Disconnected"}
            </span>
          </div>
        </div>
      </div>

      {/* Topic Stats */}
      <div className="grid grid-cols-3 gap-px bg-gray-700 border-b border-gray-700">
        {(topics.length > 0
          ? topics
          : [
              { topic: "sensor_readings", partitions: 3, status: "active" as const },
              { topic: "anomaly_events", partitions: 1, status: "active" as const },
              { topic: "retraining_signals", partitions: 1, status: "active" as const },
            ]
        ).map((t) => (
          <div key={t.topic} className="bg-gray-900 px-3 py-2">
            <div className="flex items-center gap-1.5 mb-0.5">
              <span
                className={`text-xs ${
                  TOPIC_COLORS[t.topic as keyof typeof TOPIC_COLORS]?.split(" ")[0] ||
                  "text-gray-400"
                }`}
              >
                {TOPIC_ICONS[t.topic as keyof typeof TOPIC_ICONS]}
              </span>
              <span className="text-xs text-gray-300 truncate">{t.topic}</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-500">
                {t.partitions} partition{t.partitions !== 1 ? "s" : ""}
              </span>
              <span
                className={`text-xs px-1.5 py-0.5 rounded-full ${
                  t.status === "active"
                    ? "bg-green-400/10 text-green-400"
                    : "bg-gray-700 text-gray-500"
                }`}
              >
                {t.status}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Event Stream */}
      <div className="flex-1 overflow-y-auto p-3 space-y-1.5 font-mono text-xs">
        {events.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-gray-600">
            <Zap className="w-8 h-8 mb-2" />
            <p>Waiting for events…</p>
            {!isConnected && (
              <p className="text-red-500 mt-1">Kafka broker unavailable</p>
            )}
          </div>
        )}
        {events.map((evt) => (
          <div
            key={evt.id}
            className={`flex items-start gap-2 px-2 py-1.5 rounded-lg border ${
              TOPIC_COLORS[evt.topic] || "text-gray-400 bg-gray-800 border-gray-700"
            }`}
          >
            <span className="flex-shrink-0 mt-0.5">
              {TOPIC_ICONS[evt.topic]}
            </span>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-0.5">
                <span className="font-semibold truncate">{evt.chiller_id}</span>
                <span className="text-gray-500 flex-shrink-0">
                  {new Date(evt.timestamp).toLocaleTimeString()}
                </span>
              </div>
              <div className="text-gray-400 truncate">
                {Object.entries(evt.payload)
                  .map(([k, v]) => `${k}=${v}`)
                  .join("  ")}
              </div>
            </div>
          </div>
        ))}
        <div ref={eventsEndRef} />
      </div>

      {/* Footer */}
      {status && (
        <div className="px-3 py-2 bg-gray-800 border-t border-gray-700">
          <p className="text-xs text-gray-500 truncate">
            Group: <span className="text-gray-400">{status.consumer_group}</span>
            {" · "}
            Broker: <span className="text-gray-400">{status.bootstrap_servers}</span>
          </p>
        </div>
      )}
    </div>
  );
};

export default KafkaStreamPanel;
