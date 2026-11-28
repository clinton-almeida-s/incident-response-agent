"""GCP Pub/Sub message handler — entry point for Cloud Function deployment."""

import base64
import json
import logging
import os

from .agent import Orchestrator
from .config import load_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SLACK_WEBHOOK_ENV = "SLACK_WEBHOOK_URL"


def _publish_to_slack(report: dict) -> None:
    """Send incident summary to Slack if SLACK_WEBHOOK_URL is configured."""
    webhook_url = os.environ.get(SLACK_WEBHOOK_ENV, "")
    if not webhook_url:
        logger.info("SLACK_WEBHOOK_URL not set — skipping Slack notification")
        return

    from .slack_notifier import send_slack_notification

    synthesis = report.get("synthesis", {})
    triage = report.get("triage_assessment", {})
    remediation = report.get("remediation_plan", {})

    steps = remediation.get("remediation_steps", [])
    success = send_slack_notification(
        webhook_url=webhook_url,
        severity=triage.get("severity", "?"),
        incident_id=report["incident_id"],
        summary=synthesis.get("executive_summary", ""),
        remediation_steps=steps,
    )
    logger.info("Slack notification %s", "sent" if success else "failed")


def handle_pubsub(event: dict, context) -> dict:
    """
    Cloud Function entry point triggered by Pub/Sub messages.

    Expects a Pub/Sub message with a base64-encoded JSON alert body:
        {"message": "...", "severity": "high"}

    Environment variables required:
        ANTHROPIC_API_KEY or GEMINI_API_KEY
        SLACK_WEBHOOK_URL (optional)

    Returns the generated incident report as JSON.
    """
    raw_data = event.get("data", b"")
    alert_json = base64.b64decode(raw_data).decode("utf-8") if raw_data else ""

    logger.info("Received Pub/Sub event, alert length=%d", len(alert_json))

    config = load_config()
    orch = Orchestrator(config)
    report = orch.run(alert_json)

    logger.info("Incident report generated: %s | Severity: %s",
                report["incident_id"],
                report.get("triage_assessment", {}).get("severity", "?"))

    _publish_to_slack(report)

    return report


# Allow local testing without Cloud Function context:
def main(alert_json: str):
    """Local test entry point: python -m incident_response.gcp_handler '{...}'"""
    import sys
    if len(sys.argv) > 1:
        alert_json = sys.argv[1]
    event = {"data": base64.b64encode(alert_json.encode()).decode()}
    result = handle_pubsub(event, None)
    print(json.dumps(result, indent=2, default=str))
    return result
