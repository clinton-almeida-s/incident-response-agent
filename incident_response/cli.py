import click
import json
import logging
from pathlib import Path
from typing import Any, Dict

from .config import load_config
from .agent import Orchestrator, SAMPLE_ALERT, SAMPLE_COLLECTOR, SAMPLE_TRIAGE, SAMPLE_REMEDIATION

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """Incident Response Copilot — multi-agent cloud incident triage system."""
    pass


@cli.command()
@click.option("--alert", "-a", envvar="INCIDENT_ALERT", required=False, help="JSON string or @file path with the raw alert")
@click.option("--sample", is_flag=True, help="Run with built-in sample alert data (no API keys needed)")
@click.option("--output", "-o", default=None, help="Save JSON report to file instead of stdout")
@click.option("--stage", type=click.Choice(["collector", "triage", "remediation", "full"]), default="full", show_default=True, help="Run only a specific pipeline stage (demo/debug)")
def analyze(alert: str, sample: bool, output: str, stage: str):
    """Run the incident response multi-agent pipeline."""
    if not sample and not alert:
        raise click.UsageError("Provide --alert with a JSON alert or use --sample for demo data.")

    # Load alert data
    if sample:
        click.echo("[*] Running with built-in sample alert data (--sample mode).")
        raw_alert = SAMPLE_ALERT
    else:
        if alert.startswith("@"):
            alert_path = Path(alert[1:])
            raw_alert = alert_path.read_text(encoding="utf-8").strip()
        else:
            raw_alert = alert
        # Validate JSON
        try:
            json.loads(raw_alert)
        except json.JSONDecodeError as e:
            raise click.BadParameter(f"Invalid JSON alert: {e}")

    config = load_config()
    orch = Orchestrator(config)

    if stage == "collector":
        result = orch._collector.run(raw_alert)
        click.echo(json.dumps(result, indent=2))
        return

    if stage == "triage":
        collector_result = SAMPLE_COLLECTOR if sample else orch._collector.run(raw_alert)
        result = orch._triage.run(collector_result["alert_summary"], collector_result)
        click.echo(json.dumps(result, indent=2))
        return

    if stage == "remediation":
        triage_result = SAMPLE_TRIAGE if sample else None
        if triage_result is None:
            # Need to run collector + triage first
            collector_result = orch._collector.run(raw_alert)
            triage_result = orch._triage.run(collector_result["alert_summary"], collector_result)
        result = orch._remediation.run(triage_result)
        click.echo(json.dumps(result, indent=2))
        return

    # Full pipeline
    click.echo("[*] Running full 3-agent incident response pipeline...")
    click.echo("")

    click.echo("[1/3] DataCollectorAgent — analyzing alert and planning data queries...")
    click.echo("      (Runs Cloud Logging/Monitoring query suggestions)")
    collector_result = orch._collector.run(raw_alert)
    click.echo(f"      [OK] Urgency: {collector_result.get('urgency_estimate', 'N/A')} | Team: {collector_result.get('suggested_team', 'N/A')}")

    click.echo("[2/3] TriageAgent — assessing severity and root cause hypotheses...")
    click.echo("      (Produces severity rating and immediate actions)")
    triage_result = orch._triage.run(collector_result["alert_summary"], collector_result)
    click.echo(f"      [OK] Severity: {triage_result.get('severity', 'N/A')} | Escalation: {triage_result.get('escalation_needed', False)}")

    click.echo("[3/3] RemediationAgent — generating remediation steps and post-mortem...")
    click.echo("      (Outputs GCP commands, rollback plans, comms drafts)")
    remediation_result = orch._remediation.run(triage_result)

    # Merge into final report
    report = orch._merge(collector_result, triage_result, remediation_result, raw_alert)

    output_str = json.dumps(report, indent=2, default=str)

    if output:
        out_path = Path(output)
        out_path.write_text(output_str, encoding="utf-8")
        click.echo(f"\n[+] Report saved to: {out_path}")
    else:
        click.echo("\n" + "=" * 60)
        click.echo("INCIDENT RESPONSE REPORT")
        click.echo("=" * 60)
        click.echo(output_str)

    # Print human-readable summary to stderr so JSON stays clean on stdout
    syn = report.get("synthesis", {})
    click.echo(
        f"\n[*] Incident {report['incident_id']} | "
        f"Severity: {triage_result.get('severity', '?')} | "
        f"Summary: {syn.get('executive_summary', 'see report')}",
        err=True,
    )


@cli.command()
def demo():
    """Run the full pipeline with sample data and print a formatted summary."""
    click.echo("=" * 60)
    click.echo("  INCIDENT RESPONSE COPILOT — DEMO MODE")
    click.echo("  (No API keys required — uses built-in sample data)")
    click.echo("=" * 60)
    click.echo("")
    click.echo("Sample alert:")
    click.echo(f"  {SAMPLE_ALERT[:120]}...")
    click.echo("")

    import os as _os
    _os.environ.setdefault("ANTHROPIC_API_KEY", "demo-key")
    config = load_config()
    orch = Orchestrator(config)

    # Override to use sample data directly instead of calling LLM
    report = {
        "incident_id": "INC-DEMO-0001",
        "original_alert": SAMPLE_ALERT,
        "collected_context": SAMPLE_COLLECTOR,
        "triage_assessment": SAMPLE_TRIAGE,
        "remediation_plan": SAMPLE_REMEDIATION,
        "synthesis": {
            "executive_summary": "Payment API experiencing elevated 5xx errors likely caused by a recent bad deployment. Immediate rollback recommended.",
            "severity": "P1",
            "immediate_next_steps": [
                {"priority": 1, "action": "Roll back payment-api to previous stable revision", "owner_role": "on-call engineer"},
                {"priority": 2, "action": "Review Cloud Run deployment history for recent changes", "owner_role": "platform team lead"},
                {"priority": 3, "action": "Check downstream database health and connection pools", "owner_role": "DBA/on-call"},
            ],
            "stakeholders_to_notify": [
                {"team": "payments-platform-team", "channel": "#inc-payment-api", "message_tone": "urgent"},
                {"team": "engineering-leads", "channel": "email", "message_tone": "informative"},
            ],
            "estimated_resolution_time": "15-30 min after rollback",
            "recurring_pattern_risk": "Yes - without canary gating, similar bad deploys may recur.",
        },
    }

    click.echo("[1/3] DataCollectorAgent")
    cc = report["collected_context"]
    click.echo(f"      Alert: {cc['alert_summary']}")
    click.echo(f"      Urgency: {cc['urgency_estimate'].upper()} | Likely service: {cc['likely_service']}")
    click.echo(f"      Queries planned: {len(cc['data_queries'])}")
    for dq in cc["data_queries"]:
        click.echo(f"        [{dq['source']}] {dq['reason']}")

    click.echo("")
    click.echo("[2/3] TriageAgent")
    ta = report["triage_assessment"]
    click.echo(f"      Severity: {ta['severity']}")
    click.echo(f"      Blast radius: {ta['blast_radius']}")
    for rh in ta["root_cause_hypotheses"]:
        click.echo(f"      Hypothesis ({rh['confidence']}): {rh['hypothesis']}")
    click.echo(f"      Escalation: {'YES' if ta['escalation_needed'] else 'No'}")

    click.echo("")
    click.echo("[3/3] RemediationAgent")
    rp = report["remediation_plan"]
    click.echo(f"      Remediation steps: {len(rp['remediation_steps'])}")
    for step in rp["remediation_steps"]:
        click.echo(f"      Step {step['step']}: {step['action']}")
        click.echo(f"        Command: {step['gcp_command_or_terraform'].split(chr(10))[0]}")

    click.echo("")
    click.echo("[Synthesis]")
    sy = report["synthesis"]
    click.echo(f"      {sy['executive_summary']}")
    click.echo(f"      Est. resolution: {sy['estimated_resolution_time']}")
    click.echo(f"      Recurring risk: {sy['recurring_pattern_risk']}")

    click.echo("")
    click.echo("[Communications]")
    cd = rp["communication_draft"]
    click.echo(f"      Internal: {cd['internal_notice']}")
    click.echo(f"      Status page: {cd['status_page_update']}")

    click.echo("")
    click.echo("[+] Demo complete. For real runs, set ANTHROPIC_API_KEY or GEMINI_API_KEY and use:")
    click.echo("    $ python -m incident_response analyze --sample")
    click.echo("    $ python -m incident_response analyze --alert '@my-alert.json'")


if __name__ == "__main__":
    cli()
