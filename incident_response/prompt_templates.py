"""Prompt templates for the three incident response agents."""

COLLECTOR_PROMPT = """You are a GCP Site Reliability Engineer gathering incident context.

## Alert
{alert}

## Your Task
Analyze the alert and determine what contextual data would be most valuable.
Return ONLY valid JSON with no markdown fences:

{{
  "alert_summary": "one-line summary of the alert",
  "data_queries": [
    {{
      "source": "cloud_logging | cloud_monitoring | cloud_trace",
      "query": "the specific filter/query to run",
      "time_range_hours": 2,
      "reason": "why this data matters"
    }}
  ],
  "likely_service": "affected GCP service name",
  "urgency_estimate": "critical | high | medium | low",
  "suggested_team": "who should be paged (e.g., platform-team, payments-team)"
}}
"""

TRIAGE_PROMPT = """You are a senior SRE performing incident triage.

## Alert Summary
{alert_summary}

## Collected Context
{context_json}

## Your Task
Produce a structured triage assessment as JSON only, no markdown fences:

{{
  "severity": "P1 | P2 | P3 | P4",
  "root_cause_hypotheses": [
    {{
      "hypothesis": "what you think is causing the issue",
      "confidence": "high | medium | low",
      "evidence": "why you believe this based on the data"
    }}
  ],
  "blast_radius": "which services/users are affected and how broadly",
  "immediate_actions": [
    {{
      "action": "what to do right now",
      "owner": "who should do it",
      "expected_impact": "what this action achieves"
    }}
  ],
  "escalation_needed": true | false,
  "escalation_reason": "why escalation is or isn't needed"
}}
"""

REMEDIATION_PROMPT = """You are a principal SRE writing incident remediation guidance.

## Triage Assessment
{triage_json}

## Your Task
Produce a complete remediation plan as JSON only, no markdown fences:

{{
  "remediation_steps": [
    {{
      "step": 1,
      "action": "concrete action to take",
      "gcp_command_or_terraform": "exact gcloud/cli command or Terraform snippet if applicable",
      "risk": "low | medium | high",
      "rollback_plan": "how to undo if it goes wrong"
    }}
  ],
  "post_mortem_template": {{
    "summary": "one-paragraph incident summary",
    "timeline_sections": ["detection", "response", "resolution", "follow-up"],
    "open_questions": ["what still needs investigation"],
    "prevention_recommendations": [
      {{
        "recommendation": "what to change going forward",
        "effort": "small | medium | large",
        "priority": "high | medium | low"
      }}
    ]
  }},
  "communication_draft": {{
    "internal_notice": "brief message for Slack/Teams channel",
    "status_page_update": "customer-facing status update if applicable"
  }}
}}
"""

PIPELINE_PROMPT = """You are orchestrating a multi-agent incident response pipeline.
Three specialists contributed their analysis below. Synthesize everything into one cohesive plan.

## Stage 1 — Data Collector
{collector_json}

## Stage 2 — Triage Agent
{triage_json}

## Your Task
Output a single JSON object merging both stages with actionable next steps:

{{
  "incident_id": "auto-generated short ID like INC-YYYYMMDD-XXXX",
  "executive_summary": "plain-English 2-3 sentences for leadership",
  "severity": "<from triage>",
  "immediate_next_steps": [
    {{
      "priority": 1,
      "action": "most urgent thing to do",
      "owner_role": "who owns it"
    }}
  ],
  "investigation_paths": [
    {{
      "path": "title of this investigation thread",
      "queries_to_run": ["specific queries"],
      "decision_point": "what finding would confirm/refute this path"
    }}
  ],
  "stakeholders_to_notify": [
    {{
      "team": "team name",
      "channel": "Slack/Teams/email",
      "message_tone": "urgent | informative | FYI"
    }}
  ],
  "estimated_resolution_time": "based on severity and complexity",
  "recurring_pattern_risk": "could this be part of a larger trend? yes/no + why"
}}
"""
