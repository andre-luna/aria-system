"""
Script para gerar screenshots HTML estáticos das interfaces ARIA
para uso no README e documentação do portfólio.
"""

import os

OUTPUT_DIR = "/home/ubuntu/aria-system/docs/assets/screenshots"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ─── V1: Anomaly Detection Dashboard ─────────────────────────────────────────
v1_html = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #0f172a; font-family: 'Segoe UI', sans-serif; color: #e2e8f0; width: 1280px; height: 720px; overflow: hidden; }
  .header { background: #1e293b; border-bottom: 1px solid #334155; padding: 12px 24px; display: flex; align-items: center; gap: 12px; }
  .logo { width: 32px; height: 32px; background: linear-gradient(135deg, #3b82f6, #06b6d4); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 14px; }
  .title { font-size: 16px; font-weight: 700; }
  .subtitle { font-size: 11px; color: #64748b; }
  .badge { padding: 2px 8px; border-radius: 9999px; font-size: 10px; font-weight: 600; }
  .badge-green { background: #052e16; color: #4ade80; border: 1px solid #166534; }
  .badge-red { background: #450a0a; color: #f87171; border: 1px solid #991b1b; }
  .badge-yellow { background: #422006; color: #fbbf24; border: 1px solid #92400e; }
  .content { padding: 20px 24px; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 20px; }
  .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }
  .card-label { font-size: 10px; color: #64748b; text-transform: uppercase; letter-spacing: 0.05em; }
  .card-value { font-size: 28px; font-weight: 700; margin-top: 4px; }
  .card-sub { font-size: 10px; color: #64748b; margin-top: 4px; }
  .grid-2 { display: grid; grid-template-columns: 2fr 1fr; gap: 16px; }
  .chart-area { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; height: 320px; }
  .chart-title { font-size: 12px; font-weight: 600; color: #94a3b8; margin-bottom: 12px; }
  svg { width: 100%; height: 260px; }
  .anomaly-list { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }
  .anomaly-item { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid #1e293b; }
  .dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
  .dot-red { background: #ef4444; box-shadow: 0 0 6px #ef4444; }
  .dot-yellow { background: #f59e0b; }
  .dot-green { background: #22c55e; }
  .item-name { font-size: 12px; font-weight: 600; }
  .item-sub { font-size: 10px; color: #64748b; }
  .item-score { font-size: 11px; font-weight: 700; margin-left: auto; }
  .score-red { color: #ef4444; }
  .score-yellow { color: #f59e0b; }
  .score-green { color: #22c55e; }
</style>
</head>
<body>
<div class="header">
  <div class="logo">A</div>
  <div>
    <div class="title">ARIA Platform</div>
    <div class="subtitle">Anomaly Detection Dashboard — V1</div>
  </div>
  <div style="margin-left: auto; display: flex; gap: 8px; align-items: center;">
    <span class="badge badge-green">● 4 Chillers Online</span>
    <span class="badge badge-red">⚠ 1 Critical</span>
    <span style="font-size: 11px; color: #475569;">Updated 14:32:01</span>
  </div>
</div>
<div class="content">
  <div class="grid-4">
    <div class="card">
      <div class="card-label">Anomaly Score (avg)</div>
      <div class="card-value" style="color: #f87171;">0.847</div>
      <div class="card-sub">↑ +0.12 vs last hour</div>
    </div>
    <div class="card">
      <div class="card-label">Active Anomalies</div>
      <div class="card-value" style="color: #fb923c;">3</div>
      <div class="card-sub">1 critical, 2 warning</div>
    </div>
    <div class="card">
      <div class="card-label">Inference Latency</div>
      <div class="card-value" style="color: #34d399;">38ms</div>
      <div class="card-sub">p95: 47ms</div>
    </div>
    <div class="card">
      <div class="card-label">Model Precision</div>
      <div class="card-value" style="color: #60a5fa;">94.2%</div>
      <div class="card-sub">F1: 0.91 | Recall: 0.89</div>
    </div>
  </div>
  <div class="grid-2">
    <div class="chart-area">
      <div class="chart-title">CHILLER-01 — Suction Pressure (bar) + Anomaly Score</div>
      <svg viewBox="0 0 800 240" xmlns="http://www.w3.org/2000/svg">
        <!-- Grid lines -->
        <line x1="0" y1="60" x2="800" y2="60" stroke="#1e293b" stroke-width="1"/>
        <line x1="0" y1="120" x2="800" y2="120" stroke="#1e293b" stroke-width="1"/>
        <line x1="0" y1="180" x2="800" y2="180" stroke="#1e293b" stroke-width="1"/>
        <!-- Normal zone -->
        <rect x="0" y="80" width="800" height="80" fill="#052e16" opacity="0.3"/>
        <!-- Sensor line -->
        <polyline points="0,130 80,125 160,120 240,118 320,115 400,110 480,95 560,70 640,55 720,45 800,40"
          fill="none" stroke="#3b82f6" stroke-width="2.5"/>
        <!-- Anomaly score line -->
        <polyline points="0,200 80,195 160,190 240,188 320,185 400,175 480,150 560,110 640,80 720,60 800,50"
          fill="none" stroke="#ef4444" stroke-width="2" stroke-dasharray="6,3"/>
        <!-- Anomaly markers -->
        <circle cx="640" cy="55" r="6" fill="#ef4444" opacity="0.8"/>
        <circle cx="720" cy="45" r="6" fill="#ef4444" opacity="0.8"/>
        <circle cx="800" cy="40" r="6" fill="#ef4444" opacity="0.8"/>
        <!-- Labels -->
        <text x="10" y="135" fill="#475569" font-size="10">Normal Range</text>
        <text x="650" y="45" fill="#ef4444" font-size="10" font-weight="bold">ANOMALY</text>
        <!-- Legend -->
        <line x1="10" y1="230" x2="40" y2="230" stroke="#3b82f6" stroke-width="2.5"/>
        <text x="45" y="234" fill="#94a3b8" font-size="10">Suction Pressure</text>
        <line x1="160" y1="230" x2="190" y2="230" stroke="#ef4444" stroke-width="2" stroke-dasharray="6,3"/>
        <text x="195" y="234" fill="#94a3b8" font-size="10">Anomaly Score</text>
      </svg>
    </div>
    <div class="anomaly-list">
      <div class="chart-title">Active Events</div>
      <div class="anomaly-item">
        <div class="dot dot-red"></div>
        <div>
          <div class="item-name">CHILLER-01</div>
          <div class="item-sub">Refrigerant Leak — Low Suction Pressure</div>
        </div>
        <div class="item-score score-red">0.94</div>
      </div>
      <div class="anomaly-item">
        <div class="dot dot-yellow"></div>
        <div>
          <div class="item-name">CHILLER-03</div>
          <div class="item-sub">Condenser Fouling — High Discharge Pressure</div>
        </div>
        <div class="item-score score-yellow">0.71</div>
      </div>
      <div class="anomaly-item">
        <div class="dot dot-yellow"></div>
        <div>
          <div class="item-name">CHILLER-04</div>
          <div class="item-sub">Bearing Wear — Vibration Signature</div>
        </div>
        <div class="item-score score-yellow">0.63</div>
      </div>
      <div class="anomaly-item">
        <div class="dot dot-green"></div>
        <div>
          <div class="item-name">CHILLER-02</div>
          <div class="item-sub">Normal Operation</div>
        </div>
        <div class="item-score score-green">0.08</div>
      </div>
      <div style="margin-top: 16px; padding: 10px; background: #0f172a; border-radius: 6px; border: 1px solid #1e293b;">
        <div style="font-size: 10px; color: #64748b; margin-bottom: 4px;">MODEL INFO</div>
        <div style="font-size: 11px; color: #94a3b8;">Isolation Forest v1.2.0</div>
        <div style="font-size: 10px; color: #475569;">Trained on 30d | 14 features</div>
        <div style="font-size: 10px; color: #475569;">Last retrain: 2h ago</div>
      </div>
    </div>
  </div>
</div>
</body>
</html>"""

with open(f"{OUTPUT_DIR}/v1_anomaly_dashboard.html", "w") as f:
    f.write(v1_html)

# ─── V4: Ops Command Center ───────────────────────────────────────────────────
v4_ops_html = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #020617; font-family: 'Segoe UI', sans-serif; color: #e2e8f0; width: 1280px; height: 720px; overflow: hidden; }
  .header { background: rgba(15,23,42,0.9); border-bottom: 1px solid #1e293b; padding: 12px 24px; display: flex; align-items: center; gap: 12px; backdrop-filter: blur(8px); }
  .logo { width: 32px; height: 32px; background: linear-gradient(135deg, #3b82f6, #06b6d4); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 14px; }
  .content { padding: 20px 24px; }
  .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
  .stat { background: #0f172a; border: 1px solid #1e293b; border-radius: 10px; padding: 14px; }
  .stat-label { font-size: 10px; color: #475569; text-transform: uppercase; letter-spacing: 0.05em; }
  .stat-value { font-size: 26px; font-weight: 700; margin-top: 2px; }
  .filters { display: flex; gap: 8px; margin-bottom: 16px; align-items: center; }
  .filter-label { font-size: 10px; color: #475569; text-transform: uppercase; }
  .filter-btn { padding: 4px 12px; border-radius: 6px; font-size: 11px; border: 1px solid #1e293b; background: #0f172a; color: #64748b; cursor: pointer; }
  .filter-btn.active { background: #1d4ed8; border-color: #3b82f6; color: white; }
  .events { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
  .event-card { border-radius: 10px; padding: 14px; cursor: pointer; position: relative; overflow: hidden; }
  .event-card.critical { background: rgba(127,29,29,0.25); border: 1px solid rgba(239,68,68,0.5); }
  .event-card.high { background: rgba(120,53,15,0.2); border: 1px solid rgba(245,158,11,0.4); }
  .event-card.medium { background: rgba(66,32,6,0.15); border: 1px solid rgba(251,191,36,0.3); }
  .strip { position: absolute; left: 0; top: 0; bottom: 0; width: 3px; border-radius: 10px 0 0 10px; }
  .strip-red { background: #ef4444; }
  .strip-orange { background: #f97316; }
  .strip-yellow { background: #eab308; }
  .event-header { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px; padding-left: 8px; }
  .chiller-id { font-family: monospace; font-weight: 700; font-size: 14px; }
  .sev-badge { font-size: 9px; font-weight: 700; padding: 2px 7px; border-radius: 9999px; text-transform: uppercase; }
  .sev-critical { background: rgba(239,68,68,0.2); color: #f87171; border: 1px solid rgba(239,68,68,0.5); }
  .sev-high { background: rgba(245,158,11,0.2); color: #fbbf24; border: 1px solid rgba(245,158,11,0.5); }
  .sev-medium { background: rgba(234,179,8,0.2); color: #fde047; border: 1px solid rgba(234,179,8,0.5); }
  .tier-badge { font-size: 9px; font-weight: 800; padding: 2px 7px; border-radius: 4px; text-transform: uppercase; letter-spacing: 0.05em; border: 1px solid; }
  .tier-escalate { color: #f87171; background: rgba(239,68,68,0.15); border-color: rgba(239,68,68,0.5); }
  .tier-act { color: #fb923c; background: rgba(249,115,22,0.15); border-color: rgba(249,115,22,0.5); }
  .tier-investigate { color: #fbbf24; background: rgba(245,158,11,0.15); border-color: rgba(245,158,11,0.5); }
  .fault-name { font-size: 12px; font-weight: 600; color: #f87171; padding-left: 8px; margin-bottom: 4px; }
  .hypothesis { font-size: 10px; color: #64748b; padding-left: 8px; margin-bottom: 10px; }
  .score-row { display: flex; align-items: center; gap: 8px; padding-left: 8px; margin-bottom: 4px; }
  .score-label { font-size: 9px; color: #475569; width: 48px; }
  .score-bar { flex: 1; height: 4px; background: #1e293b; border-radius: 9999px; overflow: hidden; }
  .score-fill { height: 100%; border-radius: 9999px; }
  .score-val { font-size: 9px; color: #64748b; width: 28px; text-align: right; }
  .event-footer { display: flex; justify-content: space-between; align-items: center; padding-left: 8px; margin-top: 10px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.05); }
  .status-badge { font-size: 9px; padding: 2px 7px; border-radius: 4px; }
  .status-open { background: #0f172a; color: #64748b; }
  .status-inprogress { background: rgba(59,130,246,0.15); color: #60a5fa; }
  .view-link { font-size: 9px; color: #475569; }
</style>
</head>
<body>
<div class="header">
  <div class="logo">A</div>
  <div>
    <div style="font-size: 15px; font-weight: 700;">ARIA Ops Copilot</div>
    <div style="font-size: 10px; color: #475569;">Operational Command Center — V4</div>
  </div>
  <div style="margin-left: auto; display: flex; gap: 12px; align-items: center;">
    <span style="font-size: 10px; color: #475569;">Updated 14:32:01</span>
    <button style="font-size: 10px; padding: 4px 12px; border-radius: 6px; background: #1e293b; border: 1px solid #334155; color: #94a3b8;">↻ Refresh</button>
  </div>
</div>
<div class="content">
  <div class="stats">
    <div class="stat"><div class="stat-label">Total Events</div><div class="stat-value" style="color: white;">7</div></div>
    <div class="stat"><div class="stat-label">Open</div><div class="stat-value" style="color: #60a5fa;">5</div></div>
    <div class="stat"><div class="stat-label">Critical</div><div class="stat-value" style="color: #f87171;">2</div></div>
    <div class="stat"><div class="stat-label">Act Now</div><div class="stat-value" style="color: #fb923c;">3</div></div>
  </div>
  <div class="filters">
    <span class="filter-label">Filter:</span>
    <button class="filter-btn active">All Severity</button>
    <button class="filter-btn">Critical</button>
    <button class="filter-btn">High</button>
    <button class="filter-btn">Medium</button>
    <div style="width: 1px; height: 16px; background: #1e293b; margin: 0 4px;"></div>
    <button class="filter-btn active">All Tiers</button>
    <button class="filter-btn">ESCALATE</button>
    <button class="filter-btn">ACT NOW</button>
    <button class="filter-btn">INVESTIGATE</button>
  </div>
  <div class="events">
    <!-- Card 1: Critical -->
    <div class="event-card critical">
      <div class="strip strip-red"></div>
      <div class="event-header">
        <div style="display: flex; align-items: center; gap: 8px;">
          <div style="width: 8px; height: 8px; border-radius: 50%; background: #ef4444; box-shadow: 0 0 6px #ef4444;"></div>
          <span class="chiller-id">CHILLER-01</span>
          <span class="sev-badge sev-critical">Critical</span>
        </div>
        <div style="display: flex; gap: 6px; align-items: center;">
          <span class="tier-badge tier-escalate">ESCALATE</span>
          <span style="font-size: 9px; color: #475569;">12m ago</span>
        </div>
      </div>
      <div class="fault-name">Refrigerant Leak</div>
      <div class="hypothesis">Hypothesis: low_suction_pressure</div>
      <div class="score-row"><span class="score-label">Priority</span><div class="score-bar"><div class="score-fill" style="width: 94%; background: #3b82f6;"></div></div><span class="score-val">94%</span></div>
      <div class="score-row"><span class="score-label">Urgency</span><div class="score-bar"><div class="score-fill" style="width: 91%; background: #f97316;"></div></div><span class="score-val">91%</span></div>
      <div class="event-footer"><span class="status-badge status-open">open</span><span class="view-link">View details →</span></div>
    </div>
    <!-- Card 2: Critical -->
    <div class="event-card critical">
      <div class="strip strip-red"></div>
      <div class="event-header">
        <div style="display: flex; align-items: center; gap: 8px;">
          <div style="width: 8px; height: 8px; border-radius: 50%; background: #ef4444; box-shadow: 0 0 6px #ef4444;"></div>
          <span class="chiller-id">CHILLER-03</span>
          <span class="sev-badge sev-critical">Critical</span>
        </div>
        <div style="display: flex; gap: 6px; align-items: center;">
          <span class="tier-badge tier-act">ACT NOW</span>
          <span style="font-size: 9px; color: #475569;">28m ago</span>
        </div>
      </div>
      <div class="fault-name">Compressor Fault</div>
      <div class="hypothesis">Hypothesis: bearing_wear</div>
      <div class="score-row"><span class="score-label">Priority</span><div class="score-bar"><div class="score-fill" style="width: 88%; background: #3b82f6;"></div></div><span class="score-val">88%</span></div>
      <div class="score-row"><span class="score-label">Urgency</span><div class="score-bar"><div class="score-fill" style="width: 85%; background: #f97316;"></div></div><span class="score-val">85%</span></div>
      <div class="event-footer"><span class="status-badge status-inprogress">in progress</span><span class="view-link">View details →</span></div>
    </div>
    <!-- Card 3: High -->
    <div class="event-card high">
      <div class="strip strip-orange"></div>
      <div class="event-header">
        <div style="display: flex; align-items: center; gap: 8px;">
          <div style="width: 8px; height: 8px; border-radius: 50%; background: #f97316;"></div>
          <span class="chiller-id">CHILLER-02</span>
          <span class="sev-badge sev-high">High</span>
        </div>
        <div style="display: flex; gap: 6px; align-items: center;">
          <span class="tier-badge tier-act">ACT NOW</span>
          <span style="font-size: 9px; color: #475569;">1h ago</span>
        </div>
      </div>
      <div class="fault-name" style="color: #fbbf24;">Condenser Fouling</div>
      <div class="hypothesis">Hypothesis: high_discharge_pressure</div>
      <div class="score-row"><span class="score-label">Priority</span><div class="score-bar"><div class="score-fill" style="width: 72%; background: #3b82f6;"></div></div><span class="score-val">72%</span></div>
      <div class="score-row"><span class="score-label">Urgency</span><div class="score-bar"><div class="score-fill" style="width: 68%; background: #f97316;"></div></div><span class="score-val">68%</span></div>
      <div class="event-footer"><span class="status-badge status-open">open</span><span class="view-link">View details →</span></div>
    </div>
  </div>
</div>
</body>
</html>"""

with open(f"{OUTPUT_DIR}/v4_ops_command_center.html", "w") as f:
    f.write(v4_ops_html)

# ─── V4: Event Detail with AI Recommendations ────────────────────────────────
v4_detail_html = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #020617; font-family: 'Segoe UI', sans-serif; color: #e2e8f0; width: 1280px; height: 720px; overflow: hidden; }
  .header { background: rgba(15,23,42,0.9); border-bottom: 1px solid #1e293b; padding: 10px 24px; display: flex; align-items: center; gap: 12px; }
  .logo { width: 28px; height: 28px; background: linear-gradient(135deg, #3b82f6, #06b6d4); border-radius: 6px; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 12px; }
  .content { padding: 16px 24px; display: grid; grid-template-columns: 1fr 1.4fr; gap: 16px; height: calc(720px - 52px); }
  .left { display: flex; flex-direction: column; gap: 12px; }
  .right { display: flex; flex-direction: column; gap: 12px; overflow: hidden; }
  .scores { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
  .score-card { background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; padding: 10px; }
  .score-label { font-size: 9px; color: #475569; text-transform: uppercase; }
  .score-value { font-size: 22px; font-weight: 700; margin-top: 2px; }
  .score-bar { margin-top: 6px; height: 3px; background: #1e293b; border-radius: 9999px; overflow: hidden; }
  .score-fill { height: 100%; border-radius: 9999px; }
  .hypothesis-box { background: rgba(59,130,246,0.1); border: 1px solid rgba(59,130,246,0.3); border-radius: 8px; padding: 12px; }
  .hyp-label { font-size: 9px; color: #60a5fa; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600; margin-bottom: 4px; }
  .hyp-value { font-size: 13px; font-weight: 600; color: white; }
  .context-box { background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; padding: 12px; flex: 1; overflow: hidden; }
  .box-label { font-size: 9px; color: #475569; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600; margin-bottom: 8px; }
  .context-text { font-family: monospace; font-size: 9px; color: #64748b; line-height: 1.6; }
  .context-text span { color: #94a3b8; }
  .rec-card { border-radius: 8px; padding: 12px; border: 1px solid; }
  .rec-immediate { background: rgba(127,29,29,0.2); border-color: rgba(239,68,68,0.4); }
  .rec-investigate { background: rgba(66,32,6,0.2); border-color: rgba(245,158,11,0.4); }
  .rec-mitigate { background: rgba(23,37,84,0.2); border-color: rgba(59,130,246,0.4); }
  .rec-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
  .rec-type { font-size: 9px; font-weight: 700; padding: 2px 7px; border-radius: 4px; border: 1px solid; text-transform: uppercase; letter-spacing: 0.05em; }
  .type-immediate { color: #f87171; background: rgba(239,68,68,0.15); border-color: rgba(239,68,68,0.5); }
  .type-investigate { color: #fbbf24; background: rgba(245,158,11,0.15); border-color: rgba(245,158,11,0.5); }
  .type-mitigate { color: #60a5fa; background: rgba(59,130,246,0.15); border-color: rgba(59,130,246,0.5); }
  .rec-action { font-size: 12px; font-weight: 600; color: white; margin-bottom: 4px; }
  .rec-rationale { font-size: 10px; color: #64748b; margin-bottom: 8px; }
  .rec-source { font-size: 9px; color: #3b82f6; background: rgba(59,130,246,0.1); padding: 4px 8px; border-radius: 4px; display: inline-block; margin-bottom: 8px; }
  .rec-risk { font-size: 9px; color: #f87171; background: rgba(239,68,68,0.1); padding: 4px 8px; border-radius: 4px; }
  .feedback-row { display: flex; gap: 6px; margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.05); }
  .fb-btn { flex: 1; font-size: 9px; padding: 5px; border-radius: 4px; border: 1px solid; font-weight: 600; text-align: center; }
  .fb-accept { background: rgba(21,128,61,0.2); border-color: rgba(34,197,94,0.5); color: #4ade80; }
  .fb-modify { background: #0f172a; border-color: #1e293b; color: #64748b; }
  .fb-reject { background: rgba(127,29,29,0.2); border-color: rgba(239,68,68,0.4); color: #f87171; }
</style>
</head>
<body>
<div class="header">
  <div class="logo">A</div>
  <span style="font-size: 11px; color: #475569;">←</span>
  <span style="font-size: 11px; color: #64748b;">Back</span>
  <div style="width: 1px; height: 14px; background: #1e293b; margin: 0 4px;"></div>
  <span style="font-family: monospace; font-weight: 700; font-size: 14px;">CHILLER-01</span>
  <span style="color: #475569; font-size: 12px;">—</span>
  <span style="font-size: 12px; color: #94a3b8;">Refrigerant Leak</span>
  <div style="margin-left: auto;">
    <button style="font-size: 10px; padding: 5px 14px; border-radius: 6px; background: #1d4ed8; border: 1px solid #3b82f6; color: white; font-weight: 600;">⚡ Run AI Analysis</button>
  </div>
</div>
<div class="content">
  <div class="left">
    <div class="scores">
      <div class="score-card"><div class="score-label">Priority</div><div class="score-value" style="color: #60a5fa;">94%</div><div class="score-bar"><div class="score-fill" style="width: 94%; background: #3b82f6;"></div></div></div>
      <div class="score-card"><div class="score-label">Urgency</div><div class="score-value" style="color: #fb923c;">91%</div><div class="score-bar"><div class="score-fill" style="width: 91%; background: #f97316;"></div></div></div>
      <div class="score-card"><div class="score-label">Impact</div><div class="score-value" style="color: #a78bfa;">87%</div><div class="score-bar"><div class="score-fill" style="width: 87%; background: #8b5cf6;"></div></div></div>
      <div class="score-card"><div class="score-label">Confidence</div><div class="score-value" style="color: #34d399;">89%</div><div class="score-bar"><div class="score-fill" style="width: 89%; background: #10b981;"></div></div></div>
    </div>
    <div class="hypothesis-box">
      <div class="hyp-label">Top Hypothesis</div>
      <div class="hyp-value">Refrigerant Leak — Low Suction Pressure</div>
    </div>
    <div class="context-box">
      <div class="box-label">Operational Context</div>
      <div class="context-text">
        <span>CHILLER-01</span> | Site: Plant-A | NH3 System<br>
        Suction Pressure: <span>1.2 bar</span> (normal: 2.1-2.8 bar)<br>
        Discharge Pressure: <span>14.8 bar</span> (normal: 12-14 bar)<br>
        Compression Ratio: <span>12.3</span> (normal: 4.5-6.5)<br>
        Suction Temp: <span>-18.4°C</span> | Discharge Temp: <span>+94.2°C</span><br>
        Motor Current: <span>48.2 A</span> (↑ 22% above baseline)<br>
        Superheat: <span>28.4°C</span> (normal: 5-10°C)<br><br>
        <span>HISTORICAL:</span> 3 similar events in 90d<br>
        <span>FORECAST:</span> TTF estimate: 4.2 hours<br>
        <span>RAG SOURCE:</span> NH3 Ops Manual §4.2 — Leak Indicators
      </div>
    </div>
  </div>
  <div class="right">
    <div style="font-size: 11px; font-weight: 600; color: #94a3b8;">AI Recommendations (3)</div>
    <div class="rec-card rec-immediate">
      <div class="rec-header">
        <span class="rec-type type-immediate">IMMEDIATE</span>
        <span style="font-size: 9px; color: #64748b;">Confidence: 94%</span>
      </div>
      <div class="rec-action">Initiate emergency NH3 leak inspection protocol on CHILLER-01</div>
      <div class="rec-rationale">Suction pressure dropped 43% below baseline (1.2 bar vs 2.1 bar normal). Compression ratio of 12.3 is 2.7x above normal range, indicating severe refrigerant loss.</div>
      <div class="rec-source">📄 Source: NH3 Ops Manual §4.2 — Leak Indicators (relevance: 0.94)</div>
      <div class="rec-risk">Risk if ignored: Uncontrolled NH3 release. Estimated downtime: 8-24h. Safety hazard to personnel.</div>
      <div class="feedback-row">
        <div class="fb-btn fb-accept">✓ Accept</div>
        <div class="fb-btn fb-modify">✎ Modify</div>
        <div class="fb-btn fb-reject">✗ Reject</div>
      </div>
    </div>
    <div class="rec-card rec-investigate">
      <div class="rec-header">
        <span class="rec-type type-investigate">INVESTIGATE</span>
        <span style="font-size: 9px; color: #64748b;">Confidence: 81%</span>
      </div>
      <div class="rec-action">Inspect expansion valve and liquid line sight glass for NH3 level</div>
      <div class="rec-rationale">High superheat (28.4°C vs 5-10°C normal) combined with low suction pressure suggests liquid refrigerant starvation at evaporator inlet.</div>
      <div class="rec-source">📄 Source: IIAR 2 Standard §6.3 — Expansion Device Diagnostics (relevance: 0.87)</div>
      <div class="feedback-row">
        <div class="fb-btn fb-accept">✓ Accept</div>
        <div class="fb-btn fb-modify">✎ Modify</div>
        <div class="fb-btn fb-reject">✗ Reject</div>
      </div>
    </div>
    <div class="rec-card rec-mitigate">
      <div class="rec-header">
        <span class="rec-type type-mitigate">MITIGATE</span>
        <span style="font-size: 9px; color: #64748b;">Confidence: 76%</span>
      </div>
      <div class="rec-action">Reduce compressor load to 60% and activate standby CHILLER-02</div>
      <div class="rec-rationale">Motor current at 48.2A (22% above baseline) indicates compressor overload. Load reduction will prevent motor burnout while investigation proceeds.</div>
      <div class="feedback-row">
        <div class="fb-btn fb-accept">✓ Accept</div>
        <div class="fb-btn fb-modify">✎ Modify</div>
        <div class="fb-btn fb-reject">✗ Reject</div>
      </div>
    </div>
  </div>
</div>
</body>
</html>"""

with open(f"{OUTPUT_DIR}/v4_event_detail.html", "w") as f:
    f.write(v4_detail_html)

# ─── V2: MLflow Experiment Tracking ──────────────────────────────────────────
v2_mlflow_html = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #0f172a; font-family: 'Segoe UI', sans-serif; color: #e2e8f0; width: 1280px; height: 720px; overflow: hidden; }
  .header { background: #1e293b; border-bottom: 1px solid #334155; padding: 12px 24px; display: flex; align-items: center; gap: 12px; }
  .logo { width: 32px; height: 32px; background: linear-gradient(135deg, #3b82f6, #06b6d4); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 14px; }
  .content { padding: 20px 24px; }
  .section-title { font-size: 12px; font-weight: 600; color: #64748b; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 12px; }
  .grid-2 { display: grid; grid-template-columns: 1.2fr 1fr; gap: 16px; }
  .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }
  table { width: 100%; border-collapse: collapse; }
  th { font-size: 10px; color: #475569; text-transform: uppercase; letter-spacing: 0.05em; padding: 8px 12px; text-align: left; border-bottom: 1px solid #334155; }
  td { font-size: 11px; padding: 10px 12px; border-bottom: 1px solid #1e293b; }
  tr:hover td { background: #0f172a; }
  .run-name { font-family: monospace; color: #60a5fa; }
  .metric-good { color: #4ade80; font-weight: 600; }
  .metric-ok { color: #fbbf24; font-weight: 600; }
  .metric-bad { color: #f87171; font-weight: 600; }
  .tag { font-size: 9px; padding: 2px 7px; border-radius: 9999px; }
  .tag-prod { background: #052e16; color: #4ade80; border: 1px solid #166534; }
  .tag-staging { background: #172554; color: #60a5fa; border: 1px solid #1e40af; }
  .tag-archived { background: #1c1917; color: #78716c; border: 1px solid #44403c; }
  .metrics-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-bottom: 12px; }
  .metric-box { background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; padding: 10px; }
  .metric-label { font-size: 9px; color: #475569; text-transform: uppercase; }
  .metric-value { font-size: 22px; font-weight: 700; margin-top: 2px; }
  .drift-item { display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid #1e293b; }
  .drift-name { font-size: 11px; color: #94a3b8; }
  .drift-bar { width: 100px; height: 6px; background: #1e293b; border-radius: 9999px; overflow: hidden; display: inline-block; margin: 0 8px; }
  .drift-fill { height: 100%; border-radius: 9999px; }
  .drift-val { font-size: 10px; font-weight: 600; width: 40px; text-align: right; }
</style>
</head>
<body>
<div class="header">
  <div class="logo">A</div>
  <div>
    <div style="font-size: 15px; font-weight: 700;">ARIA MLOps</div>
    <div style="font-size: 10px; color: #475569;">Experiment Tracking & Drift Monitoring — V2</div>
  </div>
  <div style="margin-left: auto; display: flex; gap: 8px;">
    <span style="font-size: 10px; padding: 4px 10px; border-radius: 6px; background: #052e16; color: #4ade80; border: 1px solid #166534;">● MLflow Connected</span>
    <span style="font-size: 10px; padding: 4px 10px; border-radius: 6px; background: #172554; color: #60a5fa; border: 1px solid #1e40af;">Airflow DAGs: 2 Active</span>
  </div>
</div>
<div class="content">
  <div class="grid-2">
    <div class="card">
      <div class="section-title">MLflow Experiment Runs — Anomaly Detector</div>
      <table>
        <tr>
          <th>Run Name</th>
          <th>F1 Score</th>
          <th>Precision</th>
          <th>Recall</th>
          <th>Status</th>
        </tr>
        <tr>
          <td><span class="run-name">iso_forest_v1.3.0</span></td>
          <td class="metric-good">0.941</td>
          <td class="metric-good">0.952</td>
          <td class="metric-good">0.931</td>
          <td><span class="tag tag-prod">Production</span></td>
        </tr>
        <tr>
          <td><span class="run-name">iso_forest_v1.2.1</span></td>
          <td class="metric-ok">0.918</td>
          <td class="metric-ok">0.924</td>
          <td class="metric-ok">0.912</td>
          <td><span class="tag tag-staging">Staging</span></td>
        </tr>
        <tr>
          <td><span class="run-name">iso_forest_v1.2.0</span></td>
          <td class="metric-ok">0.903</td>
          <td class="metric-ok">0.911</td>
          <td class="metric-bad">0.895</td>
          <td><span class="tag tag-archived">Archived</span></td>
        </tr>
        <tr>
          <td><span class="run-name">iso_forest_v1.1.0</span></td>
          <td class="metric-bad">0.871</td>
          <td class="metric-bad">0.882</td>
          <td class="metric-bad">0.861</td>
          <td><span class="tag tag-archived">Archived</span></td>
        </tr>
      </table>
      <div style="margin-top: 12px; padding: 10px; background: #0f172a; border-radius: 6px; border: 1px solid #1e293b;">
        <div style="font-size: 9px; color: #475569; margin-bottom: 6px; text-transform: uppercase;">Airflow DAG Status</div>
        <div style="display: flex; gap: 16px;">
          <div>
            <div style="font-size: 10px; color: #94a3b8;">aria_data_quality_pipeline</div>
            <div style="font-size: 9px; color: #4ade80;">● Running every 30min</div>
          </div>
          <div>
            <div style="font-size: 10px; color: #94a3b8;">aria_retraining_pipeline</div>
            <div style="font-size: 9px; color: #60a5fa;">● Scheduled 02:00 UTC</div>
          </div>
        </div>
      </div>
    </div>
    <div class="card">
      <div class="section-title">Data Drift Monitor (KS Test + PSI)</div>
      <div class="metrics-grid">
        <div class="metric-box"><div class="metric-label">Overall Drift Score</div><div class="metric-value" style="color: #fbbf24;">0.23</div></div>
        <div class="metric-box"><div class="metric-label">Features Drifted</div><div class="metric-value" style="color: #fb923c;">3 / 14</div></div>
        <div class="metric-box"><div class="metric-label">Retrain Threshold</div><div class="metric-value" style="color: #64748b;">0.25</div></div>
        <div class="metric-box"><div class="metric-label">Last Retrain</div><div class="metric-value" style="color: #4ade80; font-size: 16px;">2h ago</div></div>
      </div>
      <div>
        <div class="drift-item">
          <span class="drift-name">suction_pressure</span>
          <div style="display: flex; align-items: center;">
            <div class="drift-bar"><div class="drift-fill" style="width: 78%; background: #f97316;"></div></div>
            <span class="drift-val" style="color: #f97316;">0.78</span>
          </div>
        </div>
        <div class="drift-item">
          <span class="drift-name">compression_ratio</span>
          <div style="display: flex; align-items: center;">
            <div class="drift-bar"><div class="drift-fill" style="width: 65%; background: #fbbf24;"></div></div>
            <span class="drift-val" style="color: #fbbf24;">0.65</span>
          </div>
        </div>
        <div class="drift-item">
          <span class="drift-name">discharge_temp</span>
          <div style="display: flex; align-items: center;">
            <div class="drift-bar"><div class="drift-fill" style="width: 42%; background: #fbbf24;"></div></div>
            <span class="drift-val" style="color: #fbbf24;">0.42</span>
          </div>
        </div>
        <div class="drift-item">
          <span class="drift-name">motor_current</span>
          <div style="display: flex; align-items: center;">
            <div class="drift-bar"><div class="drift-fill" style="width: 18%; background: #4ade80;"></div></div>
            <span class="drift-val" style="color: #4ade80;">0.18</span>
          </div>
        </div>
        <div class="drift-item">
          <span class="drift-name">superheat</span>
          <div style="display: flex; align-items: center;">
            <div class="drift-bar"><div class="drift-fill" style="width: 12%; background: #4ade80;"></div></div>
            <span class="drift-val" style="color: #4ade80;">0.12</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</div>
</body>
</html>"""

with open(f"{OUTPUT_DIR}/v2_mlops_dashboard.html", "w") as f:
    f.write(v2_mlflow_html)

print(f"✅ 4 HTML screenshots gerados em {OUTPUT_DIR}")
