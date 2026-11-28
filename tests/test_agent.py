"""Tests for the incident response multi-agent pipeline."""
import json
import unittest
import unittest.mock as mock
from incident_response.agent import (
    DataCollectorAgent,
    TriageAgent,
    RemediationAgent,
    Orchestrator,
)
from incident_response.config import Config
from incident_response import agent as agent_module


def _make_config(**overrides):
    defaults = dict(claude_api_key="test-claude", gemini_api_key="", timeout=5)
    defaults.update(overrides)
    return Config(**defaults)


class TestDataCollectorAgent(unittest.TestCase):
    def test_run_returns_expected_keys(self):
        agent = DataCollectorAgent(client_name="test")
        fake = mock.MagicMock()
        fake.call.return_value = json.dumps({
            "alert_summary": "test summary",
            "data_queries": [{"source": "cloud_logging", "query": "error", "time_range_hours": 1, "reason": "x"}],
            "likely_service": "Cloud Run",
            "urgency_estimate": "high",
            "suggested_team": "team-a",
        })
        agent._client = fake
        result = agent.run("some alert")
        self.assertEqual(result["urgency_estimate"], "high")
        self.assertEqual(len(result["data_queries"]), 1)
        fake.call.assert_called_once()
        called_prompt = fake.call.call_args[0][0]
        self.assertIn("some alert", called_prompt)


class TestTriageAgent(unittest.TestCase):
    def test_run_includes_context(self):
        agent = TriageAgent(client_name="test")
        fake = mock.MagicMock()
        fake.call.return_value = json.dumps({
            "severity": "P1",
            "root_cause_hypotheses": [],
            "blast_radius": "all users",
            "immediate_actions": [],
            "escalation_needed": True,
            "escalation_reason": "revenue impact",
        })
        agent._client = fake
        result = agent.run("summary", {"key": "val"})
        self.assertEqual(result["severity"], "P1")
        called_prompt = fake.call.call_args[0][0]
        self.assertIn("summary", called_prompt)
        self.assertIn('"key": "val"', called_prompt)


class TestRemediationAgent(unittest.TestCase):
    def test_run_includes_triage(self):
        agent = RemediationAgent(client_name="test")
        fake = mock.MagicMock()
        fake.call.return_value = json.dumps({
            "remediation_steps": [],
            "post_mortem_template": {
                "summary": "",
                "timeline_sections": [],
                "open_questions": [],
                "prevention_recommendations": []
            },
            "communication_draft": {"internal_notice": "", "status_page_update": ""},
        })
        agent._client = fake
        result = agent.run({"severity": "P1"})
        self.assertIn("remediation_steps", result)
        called_prompt = fake.call.call_args[0][0]
        self.assertIn('"severity": "P1"', called_prompt)


class TestOrchestrator(unittest.TestCase):
    def test_raises_when_no_providers(self):
        config = _make_config(claude_api_key="", gemini_api_key="")
        with self.assertRaises(ValueError) as ctx:
            Orchestrator(config)
        self.assertIn("No AI provider", str(ctx.exception))

    def test_full_pipeline_calls_all_stages(self):
        config = _make_config()
        orch = Orchestrator(config)

        mock_collector = mock.MagicMock()
        mock_collector.run.return_value = {
            "alert_summary": "disk full",
            "data_queries": [],
            "likely_service": "Compute Engine",
            "urgency_estimate": "medium",
            "suggested_team": "infra",
        }

        mock_triage = mock.MagicMock()
        mock_triage.run.return_value = {
            "severity": "P2",
            "root_cause_hypotheses": [
                {"hypothesis": "log rotation broken", "confidence": "high", "evidence": "disk at 99%"}
            ],
            "blast_radius": "us-east-1 web tier",
            "immediate_actions": [
                {"action": "clear logs", "owner": "on-call", "expected_impact": "free disk"}
            ],
            "escalation_needed": False,
            "escalation_reason": "contained",
        }

        mock_remediation = mock.MagicMock()
        mock_remediation.run.return_value = {
            "remediation_steps": [
                {
                    "step": 1,
                    "action": "fix logrotate",
                    "gcp_command_or_terraform": "gcloud ...",
                    "risk": "low",
                    "rollback_plan": "undo",
                }
            ],
            "post_mortem_template": {
                "summary": "tmp",
                "timeline_sections": [],
                "open_questions": [],
                "prevention_recommendations": [],
            },
            "communication_draft": {"internal_notice": "tmp", "status_page_update": "tmp"},
        }
        mock_remediation.call.return_value = json.dumps({
            "executive_summary": "Disk full on web tier",
            "severity": "P2",
            "immediate_next_steps": [],
            "investigation_paths": [],
            "stakeholders_to_notify": [],
            "estimated_resolution_time": "1 hour",
            "recurring_pattern_risk": "no",
        })

        orch._collector = mock_collector
        orch._triage = mock_triage
        orch._remediation = mock_remediation

        report = orch.run("disk usage critical on vm-web-01")

        mock_collector.run.assert_called_once_with("disk usage critical on vm-web-01")
        self.assertEqual(mock_triage.run.call_count, 1)
        self.assertEqual(mock_remediation.run.call_count, 1)
        mock_remediation.call.assert_called_once()  # synthesis step
        self.assertTrue(report["incident_id"].startswith("INC-"))
        self.assertEqual(report["original_alert"], "disk usage critical on vm-web-01")
        self.assertEqual(report["triage_assessment"]["severity"], "P2")

    def test_merge_produces_incident_id(self):
        config = _make_config()
        orch = Orchestrator(config)
        # Patch _remediation.call to avoid hitting the real API
        with mock.patch.object(orch._remediation, 'call', return_value=json.dumps({
            "executive_summary": "test",
            "severity": "P2",
            "immediate_next_steps": [],
            "investigation_paths": [],
            "stakeholders_to_notify": [],
            "estimated_resolution_time": "1 hour",
            "recurring_pattern_risk": "no",
        })):
            report = orch._merge({}, {}, {}, "alert-x")
        self.assertTrue(report["incident_id"].startswith("INC-"))
        self.assertEqual(report["original_alert"], "alert-x")


class TestSampleData(unittest.TestCase):
    def test_sample_alert_is_defined(self):
        self.assertIsInstance(agent_module.SAMPLE_ALERT, str)
        self.assertGreater(len(agent_module.SAMPLE_ALERT), 50)

    def test_sample_structures_are_json_serializable(self):
        for name in ("SAMPLE_COLLECTOR", "SAMPLE_TRIAGE", "SAMPLE_REMEDIATION"):
            obj = getattr(agent_module, name)
            json.dumps(obj)  # must serialize without error


class TestCLICommands(unittest.TestCase):
    def test_demo_runs_without_error(self):
        from click.testing import CliRunner
        from incident_response.cli import demo
        runner = CliRunner()
        result = runner.invoke(demo)
        self.assertEqual(result.exit_code, 0, f"demo failed: {result.output}")
        self.assertIn("Demo complete", result.output)


if __name__ == "__main__":
    unittest.main()
