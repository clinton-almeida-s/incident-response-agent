"""Slack webhook notifier for incident reports."""

import logging
import time

logger = logging.getLogger(__name__)


def send_slack_notification(
    webhook_url: str,
    severity: str,
    incident_id: str,
    summary: str,
    remediation_steps: list,
) -> bool:
    """Post a formatted incident report to a Slack channel via incoming webhook."""
    import urllib.request
    import json as _json

    colors = {"P1": "#FF0000", "P2": "#FFA500", "P3": "#FFFF00", "P4": "#00BFFF"}
    color = colors.get(severity, "#808080")

    top_step = remediation_steps[0]["action"] if remediation_steps else "See full report"

    payload = _json.dumps({
        "attachments": [{
            "color": color,
            "title": f"[{severity}] Incident {incident_id}",
            "text": summary[:1000],
            "fields": [
                {"title": "Top Remediation Step", "value": top_step, "short": False},
                {"title": "Steps Count", "value": str(len(remediation_steps)), "short": True},
                {"title": "Severity", "value": severity, "short": True},
            ],
            "footer": "Incident Response Copilot",
            "ts": int(time.time()),
        }],
    }).encode("utf-8")

    req = urllib.request.Request(
        webhook_url, data=payload,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            logger.info("Slack notification sent, status=%d", resp.status)
            return resp.status == 200
    except Exception:
        logger.exception("Slack notification failed")
        return False
