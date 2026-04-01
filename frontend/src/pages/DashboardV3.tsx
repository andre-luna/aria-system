/**
 * ARIA V3 — Main Dashboard Page
 * ==============================
 * Unified operational dashboard integrating:
 *   Tab 1: Overview        — Chiller status grid + anomaly scores
 *   Tab 2: Forecasting     — LSTM multivariate forecast + Prophet TTF
 *   Tab 3: Copilot         — RAG-powered operational Q&A chat
 *   Tab 4: Stream          — Kafka real-time event feed
 *   Tab 5: MLOps           — MLflow experiments + drift monitoring
 */

import React, { useState } from "react";
import {
  LayoutDashboard,
  TrendingUp,
  Bot,
  Radio,
  FlaskConical,
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
} from "lucide-react";

// V1 / V2 components
import { MetricCard } from "../components/MetricCard";
import { ChillerCard } from "../components/ChillerCard";
import { SensorChart } from "../components/SensorChart";
import { DriftMonitor } from "../components/DriftMonitor";
import { MLOpsPanel } from "../components/MLOpsPanel";
import { ForecastChart } from "../components/ForecastChart";

// V3 components
import { CopilotChat } from "../components/CopilotChat";
import { KafkaStreamPanel } from "../components/KafkaStreamPanel";
import { LSTMForecastChart } from "../components/LSTMForecastChart";

// Hooks
import { useDashboard } from "../hooks/useDashboard";

type TabId = "overview" | "forecasting" | "copilot" | "stream" | "mlops";

const TABS: Array<{ id: TabId; label: string; icon: React.ReactNode }> = [
  { id: "overview", label: "Overview", icon: <LayoutDashboard className="w-4 h-4" /> },
  { id: "forecasting", label: "Forecasting", icon: <TrendingUp className="w-4 h-4" /> },
  { id: "copilot", label: "Copilot", icon: <Bot className="w-4 h-4" /> },
  { id: "stream", label: "Live Stream", icon: <Radio className="w-4 h-4" /> },
  { id: "mlops", label: "MLOps", icon: <FlaskConical className="w-4 h-4" /> },
];

export const DashboardV3: React.FC = () => {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [selectedChiller, setSelectedChiller] = useState<string>("CHILLER-01");
  const { data, isLoading, lastUpdated } = useDashboard();

  const anomalyCount = data?.chillers?.filter((c: any) => c.is_anomaly).length || 0;
  const totalChillers = data?.chillers?.length || 0;
  const healthyCount = totalChillers - anomalyCount;

  return (
    <div className="min-h-screen bg-gray-950 text-white flex flex-col">
      {/* Top Bar */}
      <header className="flex items-center justify-between px-6 py-3 bg-gray-900 border-b border-gray-800">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-600">
            <Activity className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="text-base font-bold text-white tracking-tight">
              ARIA <span className="text-blue-400">v3</span>
            </h1>
            <p className="text-xs text-gray-500">
              Autonomous Reliability & Intelligence Analytics
            </p>
          </div>
        </div>

        {/* Global KPIs */}
        <div className="hidden md:flex items-center gap-6">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-green-400" />
            <span className="text-sm text-gray-300">
              <span className="text-green-400 font-semibold">{healthyCount}</span>
              /{totalChillers} Healthy
            </span>
          </div>
          {anomalyCount > 0 && (
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-red-400 animate-pulse" />
              <span className="text-sm text-red-400 font-semibold">
                {anomalyCount} Anomal{anomalyCount > 1 ? "ies" : "y"}
              </span>
            </div>
          )}
          {lastUpdated && (
            <div className="flex items-center gap-1.5 text-xs text-gray-500">
              <Clock className="w-3 h-3" />
              {lastUpdated.toLocaleTimeString()}
            </div>
          )}
        </div>

        {/* Version Badge */}
        <div className="flex items-center gap-2">
          <span className="text-xs px-2 py-1 bg-purple-400/10 text-purple-400 rounded-full border border-purple-400/30">
            RAG + LSTM + Kafka
          </span>
        </div>
      </header>

      {/* Tab Navigation */}
      <nav className="flex items-center gap-1 px-6 py-2 bg-gray-900 border-b border-gray-800 overflow-x-auto">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors whitespace-nowrap ${
              activeTab === tab.id
                ? "bg-blue-600 text-white"
                : "text-gray-400 hover:text-white hover:bg-gray-800"
            }`}
          >
            {tab.icon}
            {tab.label}
            {tab.id === "overview" && anomalyCount > 0 && (
              <span className="ml-1 px-1.5 py-0.5 bg-red-500 text-white text-xs rounded-full">
                {anomalyCount}
              </span>
            )}
          </button>
        ))}
      </nav>

      {/* Tab Content */}
      <main className="flex-1 p-6 overflow-auto">
        {/* ── OVERVIEW TAB ─────────────────────────────────────────────── */}
        {activeTab === "overview" && (
          <div className="space-y-6">
            {/* KPI Cards */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <MetricCard
                title="Active Chillers"
                value={totalChillers}
                unit="units"
                trend="stable"
              />
              <MetricCard
                title="Anomalies Detected"
                value={anomalyCount}
                unit="active"
                trend={anomalyCount > 0 ? "up" : "stable"}
                alert={anomalyCount > 0}
              />
              <MetricCard
                title="Avg Anomaly Score"
                value={
                  data?.chillers?.length
                    ? (
                        data.chillers.reduce(
                          (sum: number, c: any) => sum + (c.anomaly_score || 0),
                          0
                        ) / data.chillers.length
                      ).toFixed(3)
                    : "—"
                }
                unit="score"
                trend="stable"
              />
              <MetricCard
                title="System Health"
                value={
                  totalChillers > 0
                    ? `${Math.round((healthyCount / totalChillers) * 100)}%`
                    : "—"
                }
                unit=""
                trend={healthyCount === totalChillers ? "stable" : "down"}
              />
            </div>

            {/* Chiller Cards Grid */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {(data?.chillers || []).map((chiller: any) => (
                <div
                  key={chiller.chiller_id}
                  onClick={() => setSelectedChiller(chiller.chiller_id)}
                  className={`cursor-pointer transition-all ${
                    selectedChiller === chiller.chiller_id
                      ? "ring-2 ring-blue-500 rounded-xl"
                      : ""
                  }`}
                >
                  <ChillerCard chiller={chiller} />
                </div>
              ))}
            </div>

            {/* Selected Chiller Detail */}
            {selectedChiller && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <SensorChart
                  chillerId={selectedChiller}
                  metric="suction_pressure_bar"
                  label="Suction Pressure (bar)"
                />
                <SensorChart
                  chillerId={selectedChiller}
                  metric="discharge_pressure_bar"
                  label="Discharge Pressure (bar)"
                />
              </div>
            )}
          </div>
        )}

        {/* ── FORECASTING TAB ──────────────────────────────────────────── */}
        {activeTab === "forecasting" && (
          <div className="space-y-6">
            {/* Chiller Selector */}
            <div className="flex items-center gap-3">
              <span className="text-sm text-gray-400">Chiller:</span>
              <div className="flex gap-2">
                {["CHILLER-01", "CHILLER-02", "CHILLER-03"].map((id) => (
                  <button
                    key={id}
                    onClick={() => setSelectedChiller(id)}
                    className={`text-sm px-3 py-1.5 rounded-lg border transition-colors ${
                      selectedChiller === id
                        ? "bg-blue-600 border-blue-600 text-white"
                        : "border-gray-700 text-gray-400 hover:text-white"
                    }`}
                  >
                    {id}
                  </button>
                ))}
              </div>
            </div>

            {/* LSTM Forecast (V3) */}
            <LSTMForecastChart chillerId={selectedChiller} />

            {/* Prophet Forecast (V2) */}
            <ForecastChart chillerId={selectedChiller} />
          </div>
        )}

        {/* ── COPILOT TAB ──────────────────────────────────────────────── */}
        {activeTab === "copilot" && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 h-[calc(100vh-200px)]">
            {/* Chat (2/3 width) */}
            <div className="lg:col-span-2 h-full">
              <CopilotChat chillerId={selectedChiller} />
            </div>

            {/* Context Panel (1/3 width) */}
            <div className="space-y-4">
              <div className="bg-gray-900 rounded-xl border border-gray-700 p-4">
                <h4 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
                  <Activity className="w-4 h-4 text-blue-400" />
                  Active Chiller Context
                </h4>
                <div className="space-y-2">
                  {(
                    data?.chillers?.find(
                      (c: any) => c.chiller_id === selectedChiller
                    )
                      ? Object.entries(
                          data.chillers.find(
                            (c: any) => c.chiller_id === selectedChiller
                          )
                        ).filter(([k]) =>
                          [
                            "suction_pressure_bar",
                            "discharge_pressure_bar",
                            "suction_temp_c",
                            "discharge_temp_c",
                            "compressor_current_a",
                            "anomaly_score",
                            "is_anomaly",
                            "fault_type",
                          ].includes(k)
                        )
                      : []
                  ).map(([key, value]) => (
                    <div
                      key={key}
                      className="flex items-center justify-between text-xs"
                    >
                      <span className="text-gray-500">{key}</span>
                      <span
                        className={`font-mono ${
                          key === "is_anomaly" && value
                            ? "text-red-400"
                            : "text-gray-300"
                        }`}
                      >
                        {typeof value === "number"
                          ? value.toFixed(3)
                          : String(value ?? "—")}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-gray-900 rounded-xl border border-gray-700 p-4">
                <h4 className="text-sm font-semibold text-white mb-2">
                  Knowledge Base
                </h4>
                <div className="space-y-1.5 text-xs text-gray-400">
                  <div className="flex items-center gap-2">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-400" />
                    NH₃ Chiller Operations Manual
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-400" />
                    Fault Diagnostic Procedures
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-400" />
                    Safety Protocols (NR-36 / IIAR 2)
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-400" />
                    Predictive Maintenance Guide
                  </div>
                </div>
                <p className="text-xs text-gray-600 mt-3">
                  Powered by pgvector + OpenAI embeddings
                </p>
              </div>
            </div>
          </div>
        )}

        {/* ── STREAM TAB ───────────────────────────────────────────────── */}
        {activeTab === "stream" && (
          <div className="h-[calc(100vh-200px)]">
            <KafkaStreamPanel />
          </div>
        )}

        {/* ── MLOPS TAB ────────────────────────────────────────────────── */}
        {activeTab === "mlops" && (
          <div className="space-y-6">
            <MLOpsPanel />
            <DriftMonitor chillerId={selectedChiller} />
          </div>
        )}
      </main>
    </div>
  );
};

export default DashboardV3;
