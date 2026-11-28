"""Tests for GCP handler and Slack notifier."""
import base64
import json
import unittest
import unittest.mock as mock
from incident_response.gcp_handler import handle_pubsub, _publish_to_slack
from incident_response.slack_notifier import send_slack_notification


class TestGcpHandler(unittest.TestCase):
    def test_handle_pubsub_raises_without_api_key(self):
        """Should raise ValueError when no AI provider is configured."""
        event = {"data": base64.b64encode(b'{"message":"test"}').decode()}
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(ValueError) as ctx:
                handle_pubsub(event, None)
            self.assertIn("No AI provider", str(ctx.exception))

    def test_handle_pubsub_success_with_env_keys(self):
        """Should return a report dict when API key is set."""
        alert_json = json.dumps({"message": "disk full", "severity": "high"})
        b64_data = base64.b64encode(alert_json.encode()).decode()
        event = {"data": b64_data}

        fake_config = mock.MagicMock()
        fake_config.claude_api_key = "sk-test"
        fake_config.gemini_api_key = ""
        fake_config.timeout = 5

        fake_report = {
            "incident_id": "INC-TEST-0001",
            "original_alert": alert_json,
            "triage_assessment": {"severity": "P2"},
            "synthesis": {"executive_summary": "Disk full on prod-db-01"},
            "remediation_plan": {"remediation_steps": [{"action": "free space", "step": 1}]},
        }

        with mock.patch("incident_response.gcp_handler.load_config", return_value=fake_config):
            with mock.patch("incident_response.gcp_handler.Orchestrator") as MockOrch:
                mock_orch = mock.MagicMock()
                mock_orch.run.return_value = fake_report
                MockOrch.return_value = mock_orch
                result = handle_pubsub(event, None)

        self.assertEqual(result["incident_id"], "INC-TEST-0001")
        self.assertEqual(result["triage_assessment"]["severity"], "P2")
        mock_orch.run.assert_called_once_with(alert_json)

    def test_publish_to_slack_skips_when_no_url(self):
        """_publish_to_slack should log and skip when no webhook URL."""
        with mock.patch.dict("os.environ", {}, clear=True):
            with mock.patch(
                "incident_response.slack_notifier.send_slack_notification"
            ) as mock_send:
                _publish_to_slack({})
                mock_send.assert_not_called()

    def test_publish_to_slack_calls_sender(self):
        """_publish_to_slack should call sender when SLACK_WEBHOOK_URL is set."""
        report = {
            "incident_id": "INC-TEST",
            "triage_assessment": {"severity": "P1"},
            "synthesis": {"executive_summary": "Test summary"},
            "remediation_plan": {"remediation_steps": [{"action": "run fix", "step": 1}]},
        }
        with mock.patch.dict(
            "os.environ", {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/test"}
        ):
            with mock.patch(
                "incident_response.slack_notifier.send_slack_notification", return_value=True
            ) as mock_send:
                _publish_to_slack(report)
                mock_send.assert_called_once()
                kwargs = mock_send.call_args[1]
                self.assertEqual(kwargs["severity"], "P1")
                self.assertEqual(kwargs["incident_id"], "INC-TEST")
                self.assertEqual(kwargs["summary"], "Test summary")


class TestSlackNotifier(unittest.TestCase):
    def test_send_slack_notification_urls_error(self):
        """send_slack_notification should return False when URL is unreachable."""
        result = send_slack_notification(
            webhook_url="https://invalid-url-that-does-not-exist/slack/webhook",
            severity="P1",
            incident_id="INC-TEST",
            summary="Test",
            remediation_steps=[{"action": "fix it", "step": 1}],
        )
        self.assertFalse(result)

    def test_color_mapping(self):
        """Colors should match severity levels."""
        class FakeResponse:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): pass

        color_map = {"P1": "#FF0000", "P2": "#FFA500", "P3": "#FFFF00", "P4": "#00BFFF"}
        for sev in ("P1", "P2", "P3", "P4"):
            with mock.patch("urllib.request.urlopen", return_value=FakeResponse()):
                with mock.patch("urllib.request.Request") as MockReq:
                    send_slack_notification(
                        webhook_url="https://hooks.slack.com/test",
                        severity=sev,
                        incident_id="INC-1",
                        summary="test",
                        remediation_steps=[],
                    )
                    payload = json.loads(MockReq.call_args[1]["data"])
                    actual = payload["attachments"][0]["color"]
                    self.assertEqual(actual, color_map[sev], f"Wrong color for {sev}")


if __name__ == "__main__":
    unittest.main()
