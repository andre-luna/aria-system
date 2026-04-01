/**
 * ARIA Ops Copilot — Event Detail Page (V4)
 * ==========================================
 * Full event detail view with:
 * - Event metadata and scores
 * - AI recommendations with grounding sources
 * - Human feedback controls (accept/reject/modify)
 * - Playbook suggestion and launch
 * - Audit trail timeline
 */

import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// Types
interface Recommendation {
  id: string;
  rec_type: 'immediate' | 'investigate' | 'mitigate' | 'escalate';
  action_text: string;
  rationale: string;
  risk_if_ignored: string | null;
  confidence_score: number;
  grounding_sources: Array<{ document_name: string; chunk_text: string; relevance_score: number }> | null;
  technical_explanation: string | null;
  executive_summary: string | null;
  status: string;
}

interface EventDetail {
  event: {
    id: string;
    chiller_id: string;
    fault_type: string | null;
    severity: string;
    priority_score: number;
    urgency_score: number;
    impact_score: number;
    handling_tier: string;
    status: string;
    top_hypothesis: string | null;
    hypothesis_confidence: number | null;
    context_summary: string | null;
    created_at: string;
  };
  recommendations: Recommendation[];
  suggested_playbook: { id: string; name: string; step_count: number; estimated_duration_min: number | null } | null;
  feedback_summary: { total: number; accepted: number; rejected: number; acceptance_rate: number } | null;
}

const REC_TYPE_CONFIG = {
  immediate:   { label: 'IMMEDIATE', color: 'text-red-400 border-red-500/50 bg-red-900/20' },
  investigate: { label: 'INVESTIGATE', color: 'text-yellow-400 border-yellow-500/50 bg-yellow-900/20' },
  mitigate:    { label: 'MITIGATE', color: 'text-blue-400 border-blue-500/50 bg-blue-900/20' },
  escalate:    { label: 'ESCALATE', color: 'text-orange-400 border-orange-500/50 bg-orange-900/20' },
};

const RecommendationCard: React.FC<{
  rec: Recommendation;
  onFeedback: (recId: string, decision: string, notes?: string) => void;
}> = ({ rec, onFeedback }) => {
  const [expanded, setExpanded] = useState(false);
  const [showFeedback, setShowFeedback] = useState(false);
  const [notes, setNotes] = useState('');
  const typeConfig = REC_TYPE_CONFIG[rec.rec_type] || REC_TYPE_CONFIG.investigate;

  const isPending = rec.status === 'pending';

  return (
    <div className={`border rounded-lg overflow-hidden ${
      rec.status === 'accepted' ? 'border-green-500/50 bg-green-900/10' :
      rec.status === 'rejected' ? 'border-slate-600 bg-slate-800/30 opacity-60' :
      'border-slate-700 bg-slate-900/50'
    }`}>
      <div className="p-4">
        <div className="flex items-start justify-between mb-2">
          <span className={`text-xs px-2 py-0.5 rounded border font-bold uppercase tracking-wide ${typeConfig.color}`}>
            {typeConfig.label}
          </span>
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500">
              Confidence: {(rec.confidence_score * 100).toFixed(0)}%
            </span>
            {rec.status !== 'pending' && (
              <span className={`text-xs px-2 py-0.5 rounded ${
                rec.status === 'accepted' ? 'bg-green-900/30 text-green-400' :
                rec.status === 'rejected' ? 'bg-slate-700 text-slate-400' :
                'bg-blue-900/30 text-blue-400'
              }`}>
                {rec.status}
              </span>
            )}
          </div>
        </div>

        <p className="text-sm text-white font-medium mb-2">{rec.action_text}</p>
        <p className="text-xs text-slate-400">{rec.rationale}</p>

        {rec.risk_if_ignored && (
          <div className="mt-2 p-2 rounded bg-red-900/10 border border-red-500/20">
            <p className="text-xs text-red-400">
              <span className="font-semibold">Risk if ignored:</span> {rec.risk_if_ignored}
            </p>
          </div>
        )}

        {/* Expandable details */}
        {(rec.technical_explanation || rec.grounding_sources) && (
          <button
            onClick={() => setExpanded(!expanded)}
            className="mt-3 text-xs text-blue-400 hover:text-blue-300 transition-colors"
          >
            {expanded ? '▲ Hide details' : '▼ Show technical details & sources'}
          </button>
        )}

        {expanded && (
          <div className="mt-3 space-y-3">
            {rec.technical_explanation && (
              <div className="p-3 rounded bg-slate-800 border border-slate-700">
                <p className="text-xs text-slate-400 uppercase tracking-wide mb-1 font-semibold">Technical Explanation</p>
                <p className="text-xs text-slate-300">{rec.technical_explanation}</p>
              </div>
            )}
            {rec.grounding_sources && rec.grounding_sources.length > 0 && (
              <div className="p-3 rounded bg-slate-800 border border-slate-700">
                <p className="text-xs text-slate-400 uppercase tracking-wide mb-2 font-semibold">Grounding Sources</p>
                {rec.grounding_sources.slice(0, 2).map((src, i) => (
                  <div key={i} className="mb-2 last:mb-0">
                    <p className="text-xs text-blue-400 font-medium">{src.document_name}</p>
                    <p className="text-xs text-slate-400 mt-0.5 line-clamp-2">{src.chunk_text}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Feedback controls */}
        {isPending && (
          <div className="mt-3 pt-3 border-t border-slate-700">
            {!showFeedback ? (
              <div className="flex gap-2">
                <button
                  onClick={() => onFeedback(rec.id, 'accepted')}
                  className="flex-1 text-xs py-1.5 rounded bg-green-900/30 border border-green-500/50 text-green-400 hover:bg-green-900/50 transition-colors font-semibold"
                >
                  ✓ Accept
                </button>
                <button
                  onClick={() => setShowFeedback(true)}
                  className="flex-1 text-xs py-1.5 rounded bg-slate-800 border border-slate-600 text-slate-400 hover:border-slate-500 transition-colors"
                >
                  ✎ Modify
                </button>
                <button
                  onClick={() => onFeedback(rec.id, 'rejected')}
                  className="flex-1 text-xs py-1.5 rounded bg-red-900/20 border border-red-500/30 text-red-400 hover:bg-red-900/30 transition-colors"
                >
                  ✗ Reject
                </button>
              </div>
            ) : (
              <div className="space-y-2">
                <textarea
                  value={notes}
                  onChange={e => setNotes(e.target.value)}
                  placeholder="Describe your modification or justification..."
                  className="w-full text-xs p-2 rounded bg-slate-800 border border-slate-600 text-slate-300 placeholder-slate-500 resize-none focus:outline-none focus:border-blue-500"
                  rows={2}
                />
                <div className="flex gap-2">
                  <button
                    onClick={() => { onFeedback(rec.id, 'modified', notes); setShowFeedback(false); }}
                    className="flex-1 text-xs py-1.5 rounded bg-blue-900/30 border border-blue-500/50 text-blue-400 hover:bg-blue-900/50 transition-colors"
                  >
                    Submit Modification
                  </button>
                  <button
                    onClick={() => setShowFeedback(false)}
                    className="text-xs py-1.5 px-3 rounded bg-slate-800 border border-slate-600 text-slate-400 hover:border-slate-500 transition-colors"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

const EventDetail: React.FC = () => {
  const { eventId } = useParams<{ eventId: string }>();
  const navigate = useNavigate();
  const [data, setData] = useState<EventDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [activeTab, setActiveTab] = useState<'recommendations' | 'context' | 'playbook'>('recommendations');

  const fetchDetail = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/copilot/events/${eventId}`);
      if (!res.ok) throw new Error('Failed to load event');
      setData(await res.json());
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchDetail(); }, [eventId]);

  const handleAnalyze = async () => {
    setAnalyzing(true);
    try {
      await fetch(`${API_BASE}/api/v1/copilot/events/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ event_id: eventId, persona: 'engineer' }),
      });
      await fetchDetail();
    } finally {
      setAnalyzing(false);
    }
  };

  const handleFeedback = async (recId: string, decision: string, notes?: string) => {
    await fetch(`${API_BASE}/api/v1/copilot/recommendations/${recId}/feedback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        recommendation_id: recId,
        event_id: eventId,
        decision,
        justification: notes,
        operator_id: 'operator_001',
        operator_role: 'engineer',
      }),
    });
    await fetchDetail();
  };

  const handleStartPlaybook = async () => {
    if (!data?.suggested_playbook) return;
    await fetch(`${API_BASE}/api/v1/copilot/playbooks/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        event_id: eventId,
        playbook_id: data.suggested_playbook.id,
        triggered_by: 'operator_001',
      }),
    });
    navigate(`/copilot/playbooks/${eventId}`);
  };

  if (loading) return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center">
      <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
    </div>
  );

  if (!data) return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center text-slate-400">
      Event not found
    </div>
  );

  const { event, recommendations, suggested_playbook, feedback_summary } = data;

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      {/* Header */}
      <div className="border-b border-slate-800 bg-slate-900/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button onClick={() => navigate('/copilot')} className="text-slate-400 hover:text-white transition-colors text-sm">
              ← Back
            </button>
            <div className="w-px h-4 bg-slate-700" />
            <span className="font-mono font-bold text-white">{event.chiller_id}</span>
            <span className="text-slate-400 text-sm">—</span>
            <span className="text-sm text-slate-300">
              {event.fault_type?.replace(/_/g, ' ') || 'Anomaly'}
            </span>
          </div>
          <button
            onClick={handleAnalyze}
            disabled={analyzing}
            className="text-xs px-4 py-2 rounded bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-semibold transition-colors"
          >
            {analyzing ? '⟳ Analyzing...' : '⚡ Run AI Analysis'}
          </button>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-6 py-6">
        {/* Score cards */}
        <div className="grid grid-cols-4 gap-4 mb-6">
          {[
            { label: 'Priority', value: event.priority_score, color: 'text-blue-400' },
            { label: 'Urgency', value: event.urgency_score, color: 'text-orange-400' },
            { label: 'Impact', value: event.impact_score, color: 'text-purple-400' },
            { label: 'Confidence', value: event.hypothesis_confidence || 0, color: 'text-green-400' },
          ].map(s => (
            <div key={s.label} className="bg-slate-900 border border-slate-800 rounded-lg p-4">
              <p className="text-xs text-slate-500 uppercase tracking-wide">{s.label}</p>
              <p className={`text-3xl font-bold mt-1 ${s.color}`}>{(s.value * 100).toFixed(0)}%</p>
              <div className="mt-2 h-1 bg-slate-700 rounded-full overflow-hidden">
                <div className={`h-full rounded-full ${s.color.replace('text-', 'bg-')}`} style={{ width: `${s.value * 100}%` }} />
              </div>
            </div>
          ))}
        </div>

        {/* Hypothesis banner */}
        {event.top_hypothesis && (
          <div className="mb-6 p-4 rounded-lg bg-blue-900/20 border border-blue-500/30">
            <p className="text-xs text-blue-400 uppercase tracking-wide font-semibold mb-1">Top Hypothesis</p>
            <p className="text-white font-medium">
              {event.top_hypothesis.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}
            </p>
          </div>
        )}

        {/* Tabs */}
        <div className="flex gap-1 mb-6 bg-slate-900 border border-slate-800 rounded-lg p-1 w-fit">
          {(['recommendations', 'context', 'playbook'] as const).map(tab => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`text-xs px-4 py-2 rounded font-medium transition-colors capitalize ${
                activeTab === tab ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-slate-300'
              }`}
            >
              {tab === 'recommendations' ? `Recommendations (${recommendations.length})` :
               tab === 'context' ? 'Context' : 'Playbook'}
            </button>
          ))}
        </div>

        {/* Tab content */}
        {activeTab === 'recommendations' && (
          <div className="space-y-4">
            {recommendations.length === 0 ? (
              <div className="text-center py-12 text-slate-500">
                <p>No recommendations yet. Run AI Analysis to generate them.</p>
              </div>
            ) : (
              recommendations.map(rec => (
                <RecommendationCard key={rec.id} rec={rec} onFeedback={handleFeedback} />
              ))
            )}
            {feedback_summary && feedback_summary.total > 0 && (
              <div className="p-3 rounded bg-slate-900 border border-slate-800 text-xs text-slate-400">
                Feedback: {feedback_summary.accepted} accepted / {feedback_summary.rejected} rejected
                (acceptance rate: {(feedback_summary.acceptance_rate * 100).toFixed(0)}%)
              </div>
            )}
          </div>
        )}

        {activeTab === 'context' && (
          <div className="bg-slate-900 border border-slate-800 rounded-lg p-4">
            <p className="text-xs text-slate-400 uppercase tracking-wide font-semibold mb-3">Operational Context</p>
            {event.context_summary ? (
              <pre className="text-xs text-slate-300 whitespace-pre-wrap font-mono leading-relaxed">
                {event.context_summary}
              </pre>
            ) : (
              <p className="text-slate-500 text-sm">Run AI Analysis to generate context summary.</p>
            )}
          </div>
        )}

        {activeTab === 'playbook' && (
          <div>
            {suggested_playbook ? (
              <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
                <p className="text-xs text-slate-400 uppercase tracking-wide font-semibold mb-4">Suggested Playbook</p>
                <h3 className="text-lg font-bold text-white mb-2">{suggested_playbook.name}</h3>
                <div className="flex gap-4 text-xs text-slate-400 mb-6">
                  <span>{suggested_playbook.step_count} steps</span>
                  {suggested_playbook.estimated_duration_min && (
                    <span>~{suggested_playbook.estimated_duration_min} min</span>
                  )}
                </div>
                <button
                  onClick={handleStartPlaybook}
                  className="px-6 py-2.5 rounded bg-blue-600 hover:bg-blue-500 text-white font-semibold text-sm transition-colors"
                >
                  ▶ Start Playbook Execution
                </button>
              </div>
            ) : (
              <div className="text-center py-12 text-slate-500">
                <p>No playbook suggested. Run AI Analysis first.</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default EventDetail;
