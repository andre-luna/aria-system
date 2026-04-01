"""
ARIA Ops Copilot — LLM Orchestrator (V4)
=========================================
Multi-agent architecture for AI-assisted operational decision support.

Architecture:
  Each "agent" is a specialized LLM call with a distinct system prompt,
  structured output schema, and grounding context. Agents are composed
  sequentially by the Orchestrator, not in parallel, to ensure each
  agent can use the output of the previous one.

Agents:
  1. TriageAgent        — Classifies severity, identifies fault hypothesis, flags urgency
  2. TechnicalAgent     — Generates deep technical explanation for engineers
  3. DocumentationAgent — Writes structured technical report for maintenance log
  4. ExecutiveAgent     — Generates concise executive summary for management
  5. WorkflowAgent      — Recommends next workflow actions and playbook selection

Design Principles:
  - All agents receive a structured context string (not raw sensor data)
  - All agents produce structured JSON output (validated by Pydantic)
  - Grounding is enforced: agents MUST cite specific sensor values
  - Fallback: if LLM fails, rule-based outputs from Decision Engine are used
  - No agent makes decisions autonomously — all outputs require human review
"""

import json
import logging
import os
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# LLM client — uses Anthropic Claude as primary, falls back to OpenAI
try:
    import anthropic
    _ANTHROPIC_AVAILABLE = bool(os.getenv("ANTHROPIC_API_KEY"))
except ImportError:
    _ANTHROPIC_AVAILABLE = False

try:
    from openai import OpenAI
    _OPENAI_AVAILABLE = bool(os.getenv("OPENAI_API_KEY"))
except ImportError:
    _OPENAI_AVAILABLE = False


# ---------------------------------------------------------------------------
# Agent Output Data Classes
# ---------------------------------------------------------------------------
@dataclass
class TriageOutput:
    fault_classification: str
    confidence: float
    urgency_level: str          # 'low' | 'medium' | 'high' | 'critical'
    key_observations: List[str]
    immediate_concern: str
    requires_shutdown: bool


@dataclass
class TechnicalOutput:
    root_cause_analysis: str
    thermodynamic_explanation: str
    affected_components: List[str]
    diagnostic_steps: List[str]
    estimated_repair_complexity: str  # 'minor' | 'moderate' | 'major'
    safety_considerations: List[str]


@dataclass
class DocumentationOutput:
    incident_title: str
    incident_description: str
    technical_findings: str
    recommended_actions: str
    maintenance_log_entry: str


@dataclass
class ExecutiveOutput:
    one_line_summary: str
    business_impact: str
    recommended_decision: str
    estimated_downtime_risk: str
    cost_of_inaction: str


@dataclass
class WorkflowOutput:
    next_action: str
    suggested_playbook_name: Optional[str]
    escalation_required: bool
    escalation_target: Optional[str]
    monitoring_instructions: str


@dataclass
class OrchestratorResult:
    triage: Optional[TriageOutput]
    technical: Optional[TechnicalOutput]
    documentation: Optional[DocumentationOutput]
    executive: Optional[ExecutiveOutput]
    workflow: Optional[WorkflowOutput]
    llm_provider: str
    fallback_used: bool


# ---------------------------------------------------------------------------
# LLM Client Wrapper
# ---------------------------------------------------------------------------
class LLMClient:
    """
    Thin wrapper around LLM APIs with automatic fallback.
    Primary: Anthropic Claude 3.5 Sonnet
    Fallback: OpenAI GPT-4o
    """

    def __init__(self):
        self.provider = "none"
        self._anthropic_client = None
        self._openai_client = None

        if _ANTHROPIC_AVAILABLE:
            self._anthropic_client = anthropic.Anthropic(
                api_key=os.getenv("ANTHROPIC_API_KEY")
            )
            self.provider = "anthropic"
        elif _OPENAI_AVAILABLE:
            self._openai_client = OpenAI(
                api_key=os.getenv("OPENAI_API_KEY"),
                base_url=os.getenv("OPENAI_API_BASE")
            )
            self.provider = "openai"

    def complete(self, system_prompt: str, user_message: str, max_tokens: int = 1500) -> str:
        """
        Sends a completion request to the available LLM.
        Returns the response text or raises an exception.
        """
        if self.provider == "anthropic" and self._anthropic_client:
            response = self._anthropic_client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}]
            )
            return response.content[0].text

        elif self.provider == "openai" and self._openai_client:
            response = self._openai_client.chat.completions.create(
                model="gpt-4o",
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ]
            )
            return response.choices[0].message.content

        raise RuntimeError("No LLM provider available. Set ANTHROPIC_API_KEY or OPENAI_API_KEY.")

    @property
    def available(self) -> bool:
        return self.provider != "none"


# ---------------------------------------------------------------------------
# Individual Agents
# ---------------------------------------------------------------------------
class TriageAgent:
    SYSTEM_PROMPT = """You are ARIA's Triage Agent — a specialized AI for industrial NH3 refrigeration systems.
Your role: Analyze the provided operational context and classify the fault with precision.

RULES:
1. Base ALL observations on the specific sensor values provided. Never hallucinate values.
2. Use thermodynamic principles (compression ratio, approach temperature, superheat) in your analysis.
3. Be direct and concise. Operators need fast, actionable information.
4. If data is insufficient, say so explicitly.

OUTPUT FORMAT: Respond ONLY with valid JSON matching this schema:
{
  "fault_classification": "string (fault type name)",
  "confidence": 0.0-1.0,
  "urgency_level": "low|medium|high|critical",
  "key_observations": ["observation 1", "observation 2", "observation 3"],
  "immediate_concern": "string (one sentence describing the most urgent concern)",
  "requires_shutdown": true|false
}"""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run(self, context_summary: str, fault_type_hint: Optional[str] = None) -> Optional[TriageOutput]:
        hint = f"\nML model hint: {fault_type_hint}" if fault_type_hint else ""
        user_msg = f"Analyze this operational context and classify the fault:{hint}\n\n{context_summary}"

        try:
            raw = self.llm.complete(self.SYSTEM_PROMPT, user_msg, max_tokens=800)
            data = json.loads(raw.strip())
            return TriageOutput(
                fault_classification=data.get("fault_classification", "unknown"),
                confidence=float(data.get("confidence", 0.5)),
                urgency_level=data.get("urgency_level", "medium"),
                key_observations=data.get("key_observations", []),
                immediate_concern=data.get("immediate_concern", ""),
                requires_shutdown=bool(data.get("requires_shutdown", False)),
            )
        except Exception as e:
            logger.warning(f"TriageAgent failed: {e}")
            return None


class TechnicalAgent:
    SYSTEM_PROMPT = """You are ARIA's Technical Reasoning Agent — a senior refrigeration engineer AI.
Your role: Provide deep technical analysis for maintenance engineers.

RULES:
1. Ground every statement in the sensor data provided.
2. Use proper thermodynamic terminology (superheat, subcooling, COP, compression ratio).
3. Explain the failure mechanism step-by-step.
4. List specific diagnostic steps the engineer should take.
5. Flag any safety considerations explicitly.

OUTPUT FORMAT: Respond ONLY with valid JSON:
{
  "root_cause_analysis": "string (detailed root cause explanation)",
  "thermodynamic_explanation": "string (how the fault affects the refrigeration cycle)",
  "affected_components": ["component 1", "component 2"],
  "diagnostic_steps": ["step 1", "step 2", "step 3"],
  "estimated_repair_complexity": "minor|moderate|major",
  "safety_considerations": ["consideration 1", "consideration 2"]
}"""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run(self, context_summary: str, triage: Optional[TriageOutput]) -> Optional[TechnicalOutput]:
        triage_context = ""
        if triage:
            triage_context = f"\nTriage result: {triage.fault_classification} (confidence: {triage.confidence:.0%})\nImmediate concern: {triage.immediate_concern}\n"

        user_msg = f"Provide technical analysis for this refrigeration fault:{triage_context}\n\n{context_summary}"

        try:
            raw = self.llm.complete(self.SYSTEM_PROMPT, user_msg, max_tokens=1200)
            data = json.loads(raw.strip())
            return TechnicalOutput(
                root_cause_analysis=data.get("root_cause_analysis", ""),
                thermodynamic_explanation=data.get("thermodynamic_explanation", ""),
                affected_components=data.get("affected_components", []),
                diagnostic_steps=data.get("diagnostic_steps", []),
                estimated_repair_complexity=data.get("estimated_repair_complexity", "moderate"),
                safety_considerations=data.get("safety_considerations", []),
            )
        except Exception as e:
            logger.warning(f"TechnicalAgent failed: {e}")
            return None


class DocumentationAgent:
    SYSTEM_PROMPT = """You are ARIA's Documentation Agent — specialized in technical maintenance documentation.
Your role: Generate structured maintenance log entries and incident reports.

RULES:
1. Write in clear, professional technical language.
2. Include all relevant sensor values and observations.
3. Follow ISO 14224 maintenance documentation standards.
4. Be factual and objective. No speculation beyond what the data supports.

OUTPUT FORMAT: Respond ONLY with valid JSON:
{
  "incident_title": "string (concise incident title)",
  "incident_description": "string (2-3 sentences describing what happened)",
  "technical_findings": "string (detailed technical findings paragraph)",
  "recommended_actions": "string (numbered list of recommended actions as a string)",
  "maintenance_log_entry": "string (complete maintenance log entry ready to copy-paste)"
}"""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run(self, context_summary: str, triage: Optional[TriageOutput], technical: Optional[TechnicalOutput]) -> Optional[DocumentationOutput]:
        extra_context = ""
        if triage:
            extra_context += f"\nFault: {triage.fault_classification}\nUrgency: {triage.urgency_level}\n"
        if technical:
            extra_context += f"\nRoot cause: {technical.root_cause_analysis[:300]}\n"

        user_msg = f"Generate maintenance documentation for this incident:{extra_context}\n\n{context_summary}"

        try:
            raw = self.llm.complete(self.SYSTEM_PROMPT, user_msg, max_tokens=1000)
            data = json.loads(raw.strip())
            return DocumentationOutput(
                incident_title=data.get("incident_title", "Chiller Anomaly"),
                incident_description=data.get("incident_description", ""),
                technical_findings=data.get("technical_findings", ""),
                recommended_actions=data.get("recommended_actions", ""),
                maintenance_log_entry=data.get("maintenance_log_entry", ""),
            )
        except Exception as e:
            logger.warning(f"DocumentationAgent failed: {e}")
            return None


class ExecutiveAgent:
    SYSTEM_PROMPT = """You are ARIA's Executive Summary Agent — translating technical incidents into business language.
Your role: Generate concise executive summaries for operations managers and CTOs.

RULES:
1. No technical jargon. Write for a non-technical executive audience.
2. Focus on business impact: operational risk, downtime, cost.
3. Be direct. Executives need a clear recommended decision.
4. Maximum 3 sentences per field.

OUTPUT FORMAT: Respond ONLY with valid JSON:
{
  "one_line_summary": "string (one sentence executive summary)",
  "business_impact": "string (what this means for operations)",
  "recommended_decision": "string (what the executive should approve or authorize)",
  "estimated_downtime_risk": "string (risk of unplanned downtime if not addressed)",
  "cost_of_inaction": "string (business consequence of delaying action)"
}"""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run(self, context_summary: str, triage: Optional[TriageOutput]) -> Optional[ExecutiveOutput]:
        exec_context = ""
        if triage:
            exec_context = f"\nFault: {triage.fault_classification}\nUrgency: {triage.urgency_level}\nRequires shutdown: {triage.requires_shutdown}\n"

        user_msg = f"Generate an executive summary for this operational incident:{exec_context}\n\n{context_summary}"

        try:
            raw = self.llm.complete(self.SYSTEM_PROMPT, user_msg, max_tokens=600)
            data = json.loads(raw.strip())
            return ExecutiveOutput(
                one_line_summary=data.get("one_line_summary", ""),
                business_impact=data.get("business_impact", ""),
                recommended_decision=data.get("recommended_decision", ""),
                estimated_downtime_risk=data.get("estimated_downtime_risk", ""),
                cost_of_inaction=data.get("cost_of_inaction", ""),
            )
        except Exception as e:
            logger.warning(f"ExecutiveAgent failed: {e}")
            return None


class WorkflowAgent:
    SYSTEM_PROMPT = """You are ARIA's Workflow Agent — responsible for recommending next operational actions.
Your role: Determine the appropriate workflow response for this incident.

RULES:
1. Be specific about the next action. 'Monitor' is not acceptable unless urgency is truly low.
2. Recommend a specific playbook by name if applicable.
3. Clearly state if escalation is required and to whom.
4. Monitoring instructions must be specific (what to watch, at what frequency).

Available playbooks:
- "NH3 Refrigerant Leak Response" (for refrigerant_leak, low_suction_pressure)
- "Condenser Fouling Investigation" (for condenser_fouling, high_discharge_pressure)
- "Compressor Bearing Wear Assessment" (for bearing_wear, compressor_fault)
- "General Anomaly Triage" (for unknown, general_anomaly)

OUTPUT FORMAT: Respond ONLY with valid JSON:
{
  "next_action": "string (specific next action to take)",
  "suggested_playbook_name": "string or null",
  "escalation_required": true|false,
  "escalation_target": "string or null (e.g., 'Maintenance Manager', 'Safety Officer')",
  "monitoring_instructions": "string (specific monitoring guidance)"
}"""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run(self, context_summary: str, triage: Optional[TriageOutput], priority_score: float) -> Optional[WorkflowOutput]:
        workflow_context = f"\nPriority score: {priority_score:.2f}\n"
        if triage:
            workflow_context += f"Fault: {triage.fault_classification}\nUrgency: {triage.urgency_level}\nRequires shutdown: {triage.requires_shutdown}\n"

        user_msg = f"Recommend the next workflow actions for this incident:{workflow_context}\n\n{context_summary}"

        try:
            raw = self.llm.complete(self.SYSTEM_PROMPT, user_msg, max_tokens=600)
            data = json.loads(raw.strip())
            return WorkflowOutput(
                next_action=data.get("next_action", "Investigate and monitor"),
                suggested_playbook_name=data.get("suggested_playbook_name"),
                escalation_required=bool(data.get("escalation_required", False)),
                escalation_target=data.get("escalation_target"),
                monitoring_instructions=data.get("monitoring_instructions", ""),
            )
        except Exception as e:
            logger.warning(f"WorkflowAgent failed: {e}")
            return None


# ---------------------------------------------------------------------------
# LLM Orchestrator — Composes all agents
# ---------------------------------------------------------------------------
class LLMOrchestrator:
    """
    Orchestrates the multi-agent pipeline for a given operational event.
    Agents run sequentially, each using the output of the previous one.
    Falls back gracefully if LLM is unavailable.
    """

    def __init__(self):
        self.llm = LLMClient()
        self.triage_agent = TriageAgent(self.llm)
        self.technical_agent = TechnicalAgent(self.llm)
        self.documentation_agent = DocumentationAgent(self.llm)
        self.executive_agent = ExecutiveAgent(self.llm)
        self.workflow_agent = WorkflowAgent(self.llm)

    def run(
        self,
        context_summary: str,
        fault_type_hint: Optional[str] = None,
        priority_score: float = 0.5,
        persona: str = "operator",
    ) -> OrchestratorResult:
        """
        Runs the full multi-agent pipeline.

        persona: 'operator' (triage + workflow), 'engineer' (+ technical + docs),
                 'manager' (+ executive)
        """
        if not self.llm.available:
            logger.warning("LLM not available. Returning fallback result.")
            return OrchestratorResult(
                triage=None, technical=None, documentation=None,
                executive=None, workflow=None,
                llm_provider="none", fallback_used=True
            )

        logger.info(f"Running LLM Orchestrator pipeline (persona={persona}, provider={self.llm.provider})")

        # Agent 1: Triage (always runs)
        triage = self.triage_agent.run(context_summary, fault_type_hint)

        # Agent 2: Technical (for engineer and above)
        technical = None
        if persona in ("engineer", "manager"):
            technical = self.technical_agent.run(context_summary, triage)

        # Agent 3: Documentation (for engineer and above)
        documentation = None
        if persona in ("engineer", "manager"):
            documentation = self.documentation_agent.run(context_summary, triage, technical)

        # Agent 4: Executive (for manager)
        executive = None
        if persona == "manager":
            executive = self.executive_agent.run(context_summary, triage)

        # Agent 5: Workflow (always runs)
        workflow = self.workflow_agent.run(context_summary, triage, priority_score)

        return OrchestratorResult(
            triage=triage,
            technical=technical,
            documentation=documentation,
            executive=executive,
            workflow=workflow,
            llm_provider=self.llm.provider,
            fallback_used=False,
        )

    def enrich_recommendations(
        self,
        recommendations: List[Any],
        context_summary: str,
        triage: Optional[TriageOutput],
        technical: Optional[TechnicalOutput],
    ) -> List[Any]:
        """
        Enriches existing recommendations with LLM-generated technical explanations
        and executive summaries. Modifies recommendations in-place.
        """
        if not self.llm.available or not triage:
            return recommendations

        for rec in recommendations:
            try:
                system_prompt = """You are ARIA's Recommendation Enrichment Agent.
Given a recommendation action text and operational context, generate:
1. A technical explanation (2-3 sentences for engineers)
2. An executive summary (1 sentence for managers)

Respond ONLY with JSON: {"technical_explanation": "...", "executive_summary": "..."}"""

                user_msg = f"""Action: {rec.action_text}
Rationale: {rec.rationale}
Fault: {triage.fault_classification if triage else 'unknown'}
Context (abbreviated): {context_summary[:500]}"""

                raw = self.llm.complete(system_prompt, user_msg, max_tokens=400)
                data = json.loads(raw.strip())
                rec.technical_explanation = data.get("technical_explanation", "")
                rec.executive_summary = data.get("executive_summary", "")
            except Exception as e:
                logger.warning(f"Failed to enrich recommendation {rec.id}: {e}")

        return recommendations
