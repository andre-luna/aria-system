/**
 * ARIA Ops Copilot — Executive Dashboard (V4)
 * =============================================
 * Management-level view with:
 * - Operational summary (shift/day/week)
 * - KPIs: total events, critical, resolved, AI acceptance rate
 * - Top risks table
 * - Key actions, blockers, next steps
 * - AI-generated narrative
 */

import React, { useState, useEffect } from 'react';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

interface RiskItem {
  chiller_id: string;
  fault_type: string | null;
  severity: string;
  priority_score: number;
  top_hypothesis: string | null;
}

interface ExecutiveSummary {
  period: string;
  generated_at: string;
  total_events: number;
  open_events: number;
  critical_events: number;
  resolved_events: number;
  top_risks: RiskItem[];
  narrative: string;
  key_actions: string[];
  blockers: string[];
  next_steps: string[];
  acceptance_rate: number | null;
}

const PERIOD_LABELS: Record<string, string> = {
  shift: 'Last 8 Hours',
  day: 'Last 24 Hours',
  week: 'Last 7 Days',
};


interface FeedbackStats {
  total: number;
  accepted: number;
  rejected: number;
  modified: number;
  acceptance_rate: number;
}

const ExecutiveDashboard: React.FC = () => {
  const [period, setPeriod] = useState<'shift' | 'day' | 'week'>('shift');
  const [data, setData] = useState<ExecutiveSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [feedbackStats, setFeedbackStats] = useState<FeedbackStats | null>(null);

  const fetchSummary = async (p: string) => {
    setLoading(true);
    try {
      const [summaryRes, statsRes] = await Promise.all([
        fetch(`${API_BASE}/api/v1/copilot/summary?period=${p}`),
        fetch(`${API_BASE}/api/v1/copilot/feedback/stats?days=30`),
      ]);
      if (summaryRes.ok) setData(await summaryRes.json());
      if (statsRes.ok) setFeedbackStats(await statsRes.json());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchSummary(period); }, [period]);

  const SEVERITY_COLORS: Record<string, string> = {
    critical: 'text-red-400',
    high: 'text-orange-400',
    medium: 'text-yellow-400',
    low: 'text-slate-400',
  };

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      {/* Header */}
      <div className="border-b border-slate-800 bg-slate-900/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-bold text-white">Executive Dashboard</h1>
            <p className="text-xs text-slate-400">ARIA Ops Copilot — Management View</p>
          </div>
          <div className="flex gap-1 bg-slate-800 rounded-lg p-1">
            {(['shift', 'day', 'week'] as const).map(p => (
              <button
                key={p}
                onClick={() => setPeriod(p)}
                className={`text-xs px-4 py-1.5 rounded font-medium transition-colors ${
                  period === p ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-slate-300'
                }`}
              >
                {PERIOD_LABELS[p]}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-6">
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          </div>
        ) : data ? (
          <div className="space-y-6">
            {/* KPI Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
              {[
                { label: 'Total Events', value: data.total_events, color: 'text-white', sub: PERIOD_LABELS[period] },
                { label: 'Open', value: data.open_events, color: 'text-blue-400', sub: 'Require attention' },
                { label: 'Critical', value: data.critical_events, color: 'text-red-400', sub: 'Immediate action' },
                { label: 'Resolved', value: data.resolved_events, color: 'text-green-400', sub: 'Closed' },
                {
                  label: 'AI Acceptance',
                  value: data.acceptance_rate != null ? `${(data.acceptance_rate * 100).toFixed(0)}%` : 'N/A',
                  color: data.acceptance_rate != null && data.acceptance_rate >= 0.7 ? 'text-green-400' : 'text-yellow-400',
                  sub: '30-day rate',
                },
              ].map(kpi => (
                <div key={kpi.label} className="bg-slate-900 border border-slate-800 rounded-lg p-4">
                  <p className="text-xs text-slate-500 uppercase tracking-wide">{kpi.label}</p>
                  <p className={`text-3xl font-bold mt-1 ${kpi.color}`}>{kpi.value}</p>
                  <p className="text-xs text-slate-600 mt-1">{kpi.sub}</p>
                </div>
              ))}
            </div>

            {/* Narrative */}
            <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
              <div className="flex items-center gap-2 mb-3">
                <div className="w-5 h-5 rounded bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center">
                  <span className="text-xs">A</span>
                </div>
                <p className="text-xs text-slate-400 uppercase tracking-wide font-semibold">AI Operational Narrative</p>
                <span className="text-xs text-slate-600">— Generated {new Date(data.generated_at).toLocaleTimeString()}</span>
              </div>
              <p className="text-sm text-slate-300 leading-relaxed">{data.narrative}</p>
            </div>

            {/* Actions, Blockers, Next Steps */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              {/* Key Actions */}
              <div className="bg-slate-900 border border-slate-800 rounded-lg p-4">
                <p className="text-xs text-orange-400 uppercase tracking-wide font-semibold mb-3">Key Actions</p>
                {data.key_actions.length > 0 ? (
                  <ul className="space-y-2">
                    {data.key_actions.map((action, i) => (
                      <li key={i} className="flex gap-2 text-sm text-slate-300">
                        <span className="text-orange-400 font-bold mt-0.5">{i + 1}.</span>
                        <span>{action}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No immediate actions required.</p>
                )}
              </div>

              {/* Blockers */}
              <div className="bg-slate-900 border border-slate-800 rounded-lg p-4">
                <p className="text-xs text-red-400 uppercase tracking-wide font-semibold mb-3">Blockers</p>
                {data.blockers.length > 0 ? (
                  <ul className="space-y-2">
                    {data.blockers.map((blocker, i) => (
                      <li key={i} className="flex gap-2 text-sm text-slate-300">
                        <span className="text-red-400">⚠</span>
                        <span>{blocker}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No blockers identified.</p>
                )}
              </div>

              {/* Next Steps */}
              <div className="bg-slate-900 border border-slate-800 rounded-lg p-4">
                <p className="text-xs text-green-400 uppercase tracking-wide font-semibold mb-3">Next Steps</p>
                {data.next_steps.length > 0 ? (
                  <ul className="space-y-2">
                    {data.next_steps.map((step, i) => (
                      <li key={i} className="flex gap-2 text-sm text-slate-300">
                        <span className="text-green-400">→</span>
                        <span>{step}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No next steps defined.</p>
                )}
              </div>
            </div>

            {/* Top Risks Table */}
            {data.top_risks.length > 0 && (
              <div className="bg-slate-900 border border-slate-800 rounded-lg overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-800">
                  <p className="text-xs text-slate-400 uppercase tracking-wide font-semibold">Top Risks by Priority Score</p>
                </div>
                <table className="w-full">
                  <thead>
                    <tr className="border-b border-slate-800">
                      {['Chiller', 'Fault Type', 'Severity', 'Priority Score', 'Hypothesis'].map(h => (
                        <th key={h} className="px-4 py-2 text-left text-xs text-slate-500 uppercase tracking-wide font-medium">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.top_risks.map((risk, i) => (
                      <tr key={i} className="border-b border-slate-800/50 hover:bg-slate-800/30 transition-colors">
                        <td className="px-4 py-3 font-mono text-sm text-white font-bold">{risk.chiller_id}</td>
                        <td className="px-4 py-3 text-sm text-slate-300">
                          {risk.fault_type?.replace(/_/g, ' ') || '—'}
                        </td>
                        <td className="px-4 py-3">
                          <span className={`text-xs font-semibold uppercase ${SEVERITY_COLORS[risk.severity] || 'text-slate-400'}`}>
                            {risk.severity}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-2">
                            <div className="w-16 h-1.5 bg-slate-700 rounded-full overflow-hidden">
                              <div
                                className="h-full bg-blue-500 rounded-full"
                                style={{ width: `${risk.priority_score * 100}%` }}
                              />
                            </div>
                            <span className="text-xs text-slate-400">{(risk.priority_score * 100).toFixed(0)}%</span>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-400">
                          {risk.top_hypothesis?.replace(/_/g, ' ') || '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* Feedback Stats */}
            {feedbackStats && feedbackStats.total > 0 && (
              <div className="bg-slate-900 border border-slate-800 rounded-lg p-4">
                <p className="text-xs text-slate-400 uppercase tracking-wide font-semibold mb-3">AI Recommendation Performance (30 days)</p>
                <div className="grid grid-cols-4 gap-4">
                  {[
                    { label: 'Total Feedback', value: feedbackStats.total },
                    { label: 'Accepted', value: feedbackStats.accepted, color: 'text-green-400' },
                    { label: 'Rejected', value: feedbackStats.rejected, color: 'text-red-400' },
                    { label: 'Modified', value: feedbackStats.modified, color: 'text-yellow-400' },
                  ].map(s => (
                    <div key={s.label}>
                      <p className="text-xs text-slate-500">{s.label}</p>
                      <p className={`text-xl font-bold mt-0.5 ${s.color || 'text-white'}`}>{s.value}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="text-center py-20 text-slate-500">Failed to load summary.</div>
        )}
      </div>
    </div>
  );
};

export default ExecutiveDashboard;
