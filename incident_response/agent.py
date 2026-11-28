import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from .clients import ClaudeClient, GeminiClient
from .config import Config
from .prompt_templates import COLLECTOR_PROMPT, TRIAGE_PROMPT, REMEDIATION_PROMPT, PIPELINE_PROMPT

logger = logging.getLogger(__name__)


class BaseAgent:
    """Wraps a single AI provider call with retry and JSON extraction."""

    def __init__(self, client: Optional[ClaudeClient] = None, client_name: str = "unknown"):
        self._client = client
        self._name = client_name

    def call(self, prompt: str, max_tokens: int = 4096) -> Dict[str, Any]:
        if self._client is None:
            raise RuntimeError(f"{self._name} client not initialized")
        text = self._client.call(prompt, max_tokens=max_tokens)
        return json.loads(text)


class DataCollectorAgent(BaseAgent):
    """Stage 1: Ingests an alert and determines what data to gather."""

    def run(self, alert: str) -> Dict[str, Any]:
        prompt = COLLECTOR_PROMPT.format(alert=alert)
        logger.info("[DataCollectorAgent] Analyzing alert")
        return self.call(prompt)


class TriageAgent(BaseAgent):
    """Stage 2: Assesses severity and root cause from collected context."""

    def run(self, alert_summary: str, context: Dict[str, Any]) -> Dict[str, Any]:
        prompt = TRIAGE_PROMPT.format(
            alert_summary=alert_summary,
            context_json=json.dumps(context, indent=2, default=str),
        )
        logger.info("[TriageAgent] Assessing severity and root cause")
        return self.call(prompt)


class RemediationAgent(BaseAgent):
    """Stage 3: Produces concrete remediation steps and post-mortem template."""

    def run(self, triage: Dict[str, Any]) -> Dict[str, Any]:
        prompt = REMEDIATION_PROMPT.format(triage_json=json.dumps(triage, indent=2, default=str))
        logger.info("[RemediationAgent] Generating remediation plan")
        return self.call(prompt)


class Orchestrator:
    """Coordinates the three-agent pipeline end-to-end."""

    def __init__(self, config: Config):
        providers = []
        if config.claude_api_key:
            providers.append(("claude", ClaudeClient(api_key=config.claude_api_key)))
        if config.gemini_api_key:
            providers.append(("gemini", GeminiClient(api_key=config.gemini_api_key)))
        if not providers:
            raise ValueError("No AI provider configured. Set ANTHROPIC_API_KEY or GEMINI_API_KEY.")
        # Pick first available; for production you could route per-stage
        name, client = providers[0]
        logger.info("[Orchestrator] Using %s as AI provider", name)
        self._collector = DataCollectorAgent(client, client_name=name)
        self._triage = TriageAgent(client, client_name=name)
        self._remediation = RemediationAgent(client, client_name=name)

    def run(self, alert: str) -> Dict[str, Any]:
        """Execute the full 3-agent pipeline. Returns merged incident report."""
        collector_result = self._collector.run(alert)
        logger.info("[Orchestrator] Collector stage complete")

        triage_result = self._triage.run(collector_result["alert_summary"], collector_result)
        logger.info("[Orchestrator] Triage stage complete")

        remediation_result = self._remediation.run(triage_result)
        logger.info("[Orchestrator] Remediation stage complete")

        return self._merge(collector_result, triage_result, remediation_result, alert)

    def _merge(
        self,
        collector: Dict[str, Any],
        triage: Dict[str, Any],
        remediation: Dict[str, Any],
        original_alert: str,
    ) -> Dict[str, Any]:
        now = datetime.now(tz=None).strftime("%Y%m%d-%H%M")
        incident_id = f"INC-{now}-{abs(hash(original_alert[:20])) % 10000:04X}"
        pipeline_prompt = PIPELINE_PROMPT.format(
            collector_json=json.dumps(collector, indent=2, default=str),
            triage_json=json.dumps(triage, indent=2, default=str),
        )
        # Use a fresh client call for the synthesis step
        synthesis = self._remediation.call(pipeline_prompt)
        return {
            "incident_id": incident_id,
            "original_alert": original_alert,
            "collected_context": collector,
            "triage_assessment": triage,
            "remediation_plan": remediation,
            "synthesis": synthesis,
        }


# ---------------------------------------------------------------------------
# Sample data for demo / CI without any API keys
# ---------------------------------------------------------------------------
SAMPLE_ALERT = (
    "Alert: High error rate detected in payment-api service. "
    "5xx errors spiked to 15% over the last 10 minutes on us-central1. "
    "Cloud Monitoring metric: http_server_response_count_status_5xx rising sharply. "
    "Service: Cloud Run (payment-api). Project: prod-platform."
)

SAMPLE_COLLECTOR = {
    "alert_summary": "High 5xx error rate on payment-api in us-central1",
    "data_queries": [
        {
            "source": "cloud_logging",
            "query": 'resource.type="cloud_run_revision" resource.labels.service_name="payment-api" severity>=ERROR',
            "time_range_hours": 2,
            "reason": "Find specific error logs to identify failure mode",
        },
        {
            "source": "cloud_monitoring",
            "query": "metric.type=\"run.googleapis.com/request_count\" status_code>=500",
            "time_range_hours": 1,
            "reason": "Confirm error spike and check if it correlates with deployments",
        },
    ],
    "likely_service": "Cloud Run (payment-api)",
    "urgency_estimate": "critical",
    "suggested_team": "payments-platform-team",
}

SAMPLE_TRIAGE = {
    "severity": "P1",
    "root_cause_hypotheses": [
        {
            "hypothesis": "Bad deployment rolled out 12 minutes ago introduced a bug causing unhandled exceptions",
            "confidence": "high",
            "evidence": "Spike is abrupt and correlates with deployment timestamp; no gradual degradation",
        },
        {
            "hypothesis": "Downstream database connection pool exhaustion under load",
            "confidence": "medium",
            "evidence": "Payment API calls RDS; connection errors often surface as 5xx",
        },
    ],
    "blast_radius": "All payment processing requests in us-central1. Estimated 2000 affected transactions/hour.",
    "immediate_actions": [
        {
            "action": "Roll back payment-api to previous stable revision",
            "owner": "on-call engineer",
            "expected_impact": "Restore service immediately; buy time for root cause analysis",
        },
        {
            "action": "Check Cloud Run concurrency and instance count metrics",
            "owner": "on-call engineer",
            "expected_impact": "Determine if autoscaling is keeping up or hitting limits",
        },
    ],
    "escalation_needed": True,
    "escalation_reason": "P1 severity affecting revenue-generating payment flow",
}

SAMPLE_REMEDIATION = {
    "remediation_steps": [
        {
            "step": 1,
            "action": "Roll back to previous revision",
            "gcp_command_or_terraform": 'gcloud run revisions list --service=payment-api --region=us-central1\ngcloud run revisions rollback PAYMENT-API-REVISION --region=us-central1',
            "risk": "low",
            "rollback_plan": "Re-promote current revision if rollback causes new issues",
        },
        {
            "step": 2,
            "action": "Add circuit breaker for downstream DB calls",
            "gcp_command_or_terraform": "# Add to payment-api container image\ngcloud run deploy payment-api --region=us-central1 --image=gcr.io/PROJECT/payment-api:latest",
            "risk": "medium",
            "rollback_plan": "Remove circuit breaker config and redeploy",
        },
        {
            "step": 3,
            "action": "Increase Cloud Run max instances as temporary measure",
            "gcp_command_or_terraform": 'gcloud run services update payment-api --region=us-central1 --max-instances=200',
            "risk": "low",
            "rollback_plan": "gcloud run services update payment-api --region=us-central1 --max-instances=100",
        },
    ],
    "post_mortem_template": {
        "summary": "Payment-api experienced a P1 incident with 15% 5xx error rate impacting US customers for approximately 45 minutes before rollback restored service.",
        "timeline_sections": ["detection", "response", "resolution", "follow-up"],
        "open_questions": ["What specific change in the bad deployment caused the exceptions?", "Was the deployment gated by canary?"],
        "prevention_recommendations": [
            {"recommendation": "Implement canary deployments with automated error-rate rollback", "effort": "medium", "priority": "high"},
            {"recommendation": "Add synthetic monitoring for payment flow", "effort": "small", "priority": "high"},
        ],
    },
    "communication_draft": {
        "internal_notice": "[P1] P1 incident: payment-api returning 5xx errors. Rollback deployed at HH:MM. Investigating root cause. Status updates every 15 min in #inc-payment-api.",
        "status_page_update": "We are investigating elevated error rates on payment processing. Our team is working to restore service.",
    },
}
