/**
 * ARIA Ops Copilot — Ops Command Center (V4)
 * ============================================
 * Main operational dashboard for the decision-support layer.
 * Shows the prioritized event queue with real-time status, severity badges,
 * handling tier indicators, and quick-action buttons.
 */

import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';

// Types
interface EventQueueItem {
  id: string;
  chiller_id: string;
  fault_type: string | null;
  severity: 'low' | 'medium' | 'high' | 'critical';
  priority_score: number;
  urgency_score: number;
  handling_tier: 'monitor' | 'investigate' | 'act_now' | 'escalate';
  status: 'open' | 'in_progress' | 'resolved' | 'dismissed';
  top_hypothesis: string | null;
  created_at: string;
}

interface EventQueueResponse {
  events: EventQueueItem[];
  total: number;
  open_count: number;
  critical_count: number;
  act_now_count: number;
}

// Config
const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const POLL_INTERVAL_MS = 15000;

// Severity styling
const SEVERITY_CONFIG = {
  critical: { bg: 'bg-red-900/40', border: 'border-red-500', text: 'text-red-400', badge: 'bg-red-500/20 text-red-300 border border-red-500/50', dot: 'bg-red-500 animate-pulse' },
  high:     { bg: 'bg-orange-900/20', border: 'border-orange-500/50', text: 'text-orange-400', badge: 'bg-orange-500/20 text-orange-300 border border-orange-500/50', dot: 'bg-orange-500' },
  medium:   { bg: 'bg-yellow-900/10', border: 'border-yellow-500/30', text: 'text-yellow-400', badge: 'bg-yellow-500/20 text-yellow-300 border border-yellow-500/50', dot: 'bg-yellow-500' },
  low:      { bg: 'bg-slate-800/40', border: 'border-slate-600', text: 'text-slate-400', badge: 'bg-slate-700 text-slate-300 border border-slate-600', dot: 'bg-slate-500' },
};

const TIER_CONFIG = {
  escalate:    { label: 'ESCALATE', color: 'text-red-400 bg-red-900/30 border-red-500/50' },
  act_now:     { label: 'ACT NOW', color: 'text-orange-400 bg-orange-900/30 border-orange-500/50' },
  investigate: { label: 'INVESTIGATE', color: 'text-yellow-400 bg-yellow-900/30 border-yellow-500/50' },
  monitor:     { label: 'MONITOR', color: 'text-slate-400 bg-slate-800 border-slate-600' },
};

// Score bar component
const ScoreBar: React.FC<{ value: number; color: string; label: string }> = ({ value, color, label }) => (
  <div className="flex items-center gap-2">
    <span className="text-xs text-slate-500 w-16">{label}</span>
    <div className="flex-1 h-1.5 bg-slate-700 rounded-full overflow-hidden">
      <div className={`h-full rounded-full ${color}`} style={{ width: `${value * 100}%` }} />
    </div>
    <span className="text-xs text-slate-400 w-8 text-right">{(value * 100).toFixed(0)}%</span>
  </div>
);

// Event card component
const EventCard: React.FC<{ event: EventQueueItem; onClick: () => void }> = ({ event, onClick }) => {
  const sev = SEVERITY_CONFIG[event.severity];
  const tier = TIER_CONFIG[event.handling_tier];
  const age = getRelativeTime(event.created_at);

  return (
    <div
      onClick={onClick}
      className={`relative border rounded-lg p-4 cursor-pointer transition-all duration-200 hover:scale-[1.01] hover:shadow-lg hover:shadow-black/30 ${sev.bg} ${sev.border}`}
    >
      {/* Priority indicator strip */}
      <div className={`absolute left-0 top-0 bottom-0 w-1 rounded-l-lg ${sev.dot.replace('animate-pulse', '')}`} />

      <div className="ml-2">
        {/* Header row */}
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${sev.dot}`} />
            <span className="font-mono font-bold text-white text-sm">{event.chiller_id}</span>
            <span className={`text-xs px-2 py-0.5 rounded-full font-semibold uppercase ${sev.badge}`}>
              {event.severity}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span className={`text-xs px-2 py-0.5 rounded border font-bold uppercase tracking-wide ${tier.color}`}>
              {tier.label}
            </span>
            <span className="text-xs text-slate-500">{age}</span>
          </div>
        </div>

        {/* Fault type */}
        <div className="mb-3">
          <p className={`text-sm font-semibold ${sev.text}`}>
            {event.fault_type ? event.fault_type.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()) : 'Unclassified Anomaly'}
          </p>
          {event.top_hypothesis && (
            <p className="text-xs text-slate-400 mt-0.5">
              Hypothesis: <span className="text-slate-300">{event.top_hypothesis.replace(/_/g, ' ')}</span>
            </p>
          )}
        </div>

        {/* Score bars */}
        <div className="space-y-1">
          <ScoreBar value={event.priority_score} color="bg-blue-500" label="Priority" />
          <ScoreBar value={event.urgency_score} color="bg-orange-500" label="Urgency" />
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between mt-3 pt-2 border-t border-slate-700/50">
          <span className={`text-xs px-2 py-0.5 rounded ${
            event.status === 'in_progress' ? 'bg-blue-900/30 text-blue-400' : 'bg-slate-700 text-slate-400'
          }`}>
            {event.status.replace('_', ' ')}
          </span>
          <span className="text-xs text-slate-500 hover:text-slate-300 transition-colors">
            View details →
          </span>
        </div>
      </div>
    </div>
  );
};

// Main component
const OpsCommandCenter: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<EventQueueResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filterSeverity, setFilterSeverity] = useState<string>('');
  const [filterTier, setFilterTier] = useState<string>('');
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const fetchEvents = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (filterSeverity) params.set('severity', filterSeverity);
      const res = await fetch(`${API_BASE}/api/v1/copilot/events?${params}`);
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      const json: EventQueueResponse = await res.json();
      setData(json);
      setLastUpdated(new Date());
      setError(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }, [filterSeverity]);

  useEffect(() => {
    fetchEvents();
    const interval = setInterval(fetchEvents, POLL_INTERVAL_MS);
    return () => clearInterval(interval);
  }, [fetchEvents]);

  const filteredEvents = data?.events.filter(e =>
    !filterTier || e.handling_tier === filterTier
  ) ?? [];

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      {/* Header */}
      <div className="border-b border-slate-800 bg-slate-900/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center">
                <span className="text-xs font-bold">A</span>
              </div>
              <div>
                <h1 className="text-lg font-bold text-white">ARIA Ops Copilot</h1>
                <p className="text-xs text-slate-400">Operational Command Center</p>
              </div>
            </div>
            <div className="flex items-center gap-4">
              {lastUpdated && (
                <span className="text-xs text-slate-500">
                  Updated {lastUpdated.toLocaleTimeString()}
                </span>
              )}
              <button
                onClick={fetchEvents}
                className="text-xs px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors"
              >
                ↻ Refresh
              </button>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-6">
        {/* Stats row */}
        {data && (
          <div className="grid grid-cols-4 gap-4 mb-6">
            {[
              { label: 'Total Events', value: data.total, color: 'text-white' },
              { label: 'Open', value: data.open_count, color: 'text-blue-400' },
              { label: 'Critical', value: data.critical_count, color: 'text-red-400' },
              { label: 'Act Now', value: data.act_now_count, color: 'text-orange-400' },
            ].map(stat => (
              <div key={stat.label} className="bg-slate-900 border border-slate-800 rounded-lg p-4">
                <p className="text-xs text-slate-500 uppercase tracking-wide">{stat.label}</p>
                <p className={`text-3xl font-bold mt-1 ${stat.color}`}>{stat.value}</p>
              </div>
            ))}
          </div>
        )}

        {/* Filters */}
        <div className="flex items-center gap-3 mb-6">
          <span className="text-xs text-slate-500 uppercase tracking-wide">Filter:</span>
          {(['', 'critical', 'high', 'medium', 'low'] as const).map(s => (
            <button
              key={s || 'all'}
              onClick={() => setFilterSeverity(s)}
              className={`text-xs px-3 py-1.5 rounded border transition-colors ${
                filterSeverity === s
                  ? 'bg-blue-600 border-blue-500 text-white'
                  : 'bg-slate-800 border-slate-700 text-slate-400 hover:border-slate-500'
              }`}
            >
              {s || 'All Severity'}
            </button>
          ))}
          <div className="w-px h-4 bg-slate-700 mx-1" />
          {(['', 'escalate', 'act_now', 'investigate', 'monitor'] as const).map(t => (
            <button
              key={t || 'all-tier'}
              onClick={() => setFilterTier(t)}
              className={`text-xs px-3 py-1.5 rounded border transition-colors ${
                filterTier === t
                  ? 'bg-blue-600 border-blue-500 text-white'
                  : 'bg-slate-800 border-slate-700 text-slate-400 hover:border-slate-500'
              }`}
            >
              {t ? TIER_CONFIG[t as keyof typeof TIER_CONFIG].label : 'All Tiers'}
            </button>
          ))}
        </div>

        {/* Event queue */}
        {loading && (
          <div className="flex items-center justify-center py-20">
            <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          </div>
        )}

        {error && (
          <div className="bg-red-900/20 border border-red-500/50 rounded-lg p-4 text-red-400 text-sm">
            Failed to load events: {error}
          </div>
        )}

        {!loading && !error && filteredEvents.length === 0 && (
          <div className="text-center py-20 text-slate-500">
            <p className="text-4xl mb-3">✓</p>
            <p className="text-lg font-medium text-slate-400">No active events</p>
            <p className="text-sm mt-1">All monitored chillers are operating normally.</p>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
          {filteredEvents.map(event => (
            <EventCard
              key={event.id}
              event={event}
              onClick={() => navigate(`/copilot/events/${event.id}`)}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

// Utility
function getRelativeTime(isoString: string): string {
  const diff = Date.now() - new Date(isoString).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

export default OpsCommandCenter;
