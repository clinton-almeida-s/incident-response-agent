# Incident Response Copilot

Multi-agent AI system for cloud incident triage, root cause analysis, and remediation planning.

## Architecture

Three specialized agents orchestrate the response pipeline:

```
Alert Input → DataCollectorAgent → TriageAgent → RemediationAgent → Merged Report
                (query planning)      (severity)     (remediation +          (JSON output)
                                           (root cause)    (post-mortem template)
                                           (blast radius)  (comms drafts))
```

Each agent is an independent class with its own prompt template, client abstraction, and test coverage. The `Orchestrator` coordinates the pipeline and merges outputs into a single structured report.

## Tech Stack

- **Python 3.10+** — same style as [FinOps Boardroom Agent](../finops-report)
- **Anthropic Claude** / **Google Gemini** — dual-provider with automatic fallback
- **Click** — CLI with subcommands (`analyze`, `demo`)
- **JSON-structured prompts** — each agent returns typed JSON for pipeline composition

## Key Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Provider selection | Claude or Gemini via env vars | Matches existing FinOps pattern; easy to swap per-stage in future |
| Mock mode | Built-in sample data, no API keys needed | Anyone can clone-and-run immediately — critical for portfolio visibility |
| Stage isolation | Each agent is a standalone class | Shows architecture thinking; easy to test, extend, or call independently |
| Output format | Pure JSON + human-readable CLI summary | Machine-parsable for CI/CD integration; readable for humans |
| Incremental execution | `--stage collector|triage|remediation|full` | Debug individual stages without rerunning the whole pipeline |

## Usage

```bash
# Install dependencies
pip install -r requirements.txt

# Configure API keys (copy .env.example and set your key)
cp .env.example .env
# Edit .env and paste your ANTHROPIC_API_KEY

# Run demo with sample data (no API keys required)
python -m incident_response demo

# Analyze a real alert from JSON file
python -m incident_response analyze --alert @my-alert.json

# Single stage debugging
python -m incident_response analyze --stage triage --alert @my-alert.json

# Save full report to file
python -m incident_response analyze --alert @my-alert.json --output report.json
```

## Sample Scenarios

The built-in demo simulates a realistic GCP incident:

> *"High error rate detected in payment-api service. 5xx errors spiked to 15% over the last 10 minutes on us-central1."*

Plus three ready-to-run alert scenarios covering distinct failure classes:

| Scenario | Alert | Output | Result |
|----------|-------|--------|--------|
| **CPU spike** (VM) | `test-alert.json` — `{"message":"CPU spike on vm-01","severity":"high"}` | `demo_output.txt` | P1 — scaling pressure, gcloud compute remediation |
| **Disk full** (DB) | `test-alert2.json` — `{"message":"Disk usage at 99% on prod-db-01","severity":"critical"}` | `demo_output2.txt` | P1 — capacity exhaustion, volume expansion + failover plan |
| **Auth outage** (IDP) | `test-alert3.json` — `{"message":"Unexpected auth failures on login service","severity":"critical"}` | `demo_output3.txt` | P1 — credential-stuffing / IDP failure, containment + rollback steps |

Run any of them:

```bash
python -m incident_response analyze --alert @test-alert2.json
```

Expected output includes:
- **Data queries** for Cloud Logging and Monitoring
- **Severity classification** (P1) with root cause hypotheses
- **Remediation steps** with exact `gcloud` commands and rollback plans
- **Post-mortem template** and communication drafts

## Testing

```bash
python -m pytest tests/ -v
# 15 tests covering:
#   - Each agent's prompt construction and output structure
#   - Orchestrator pipeline coordination
#   - Error handling (no providers configured)
#   - CLI command execution
#   - GCP Pub/Sub handler and Slack notifications
```

## Extending This

- **Add real GCP integration**: Connect `DataCollectorAgent` to actual Cloud Logging/Monitoring APIs using `google-cloud-logging` and `google-cloud-monitoring`
- **Multi-cloud support**: Abstract alert format to work with AWS CloudWatch and Azure Monitor alerts
- **Web dashboard**: Streamlit app showing incident timeline and agent reasoning

## GCP Deployment (Pub/Sub → Cloud Run)

Zero-config local testing; deploy to GCP with a single script when ready.

### Prerequisites

```bash
# Install gcloud CLI, authenticate, set your project
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
```

### Quick Deploy

```powershell
# PowerShell
$env:PROJECT_ID="your-gcp-project-id"
.\deploy-gcp.ps1
```

```bash
# Bash / Git Bash
PROJECT_ID=your-gcp-project-id ./deploy-gcp.sh
```

The script enables required APIs, builds the Docker image via Cloud Build, and deploys to Cloud Run managed (auto-scales 0→5 instances).

### Optional: Slack Notifications

```bash
# Add SLACK_WEBHOOK_URL to .env or pass as env var during deploy
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/XXX/YYY/ZZZ"
```

P1/P2 incidents post a color-coded card to your Slack channel automatically.

### Create the Event Pipeline

```bash
# Create topic
gcloud pubsub topics create incident-alerts --project=$PROJECT_ID

# Bind trigger (the Cloud Run service account gets invoked on publish)
gcloud run services add-iam-policy-binding incident-response-agent \
    --member=allUsers --role=roles/run.invoker \
    --platform managed --region us-central1 --project=$PROJECT_ID

# Publish a test alert
gcloud pubsub topics publish incident-alerts \
    --message='{"message":"CPU spike on vm-01","severity":"high"}' \
    --project=$PROJECT_ID
```

### Test Locally (No Cloud Required)

```bash
python -m incident_response.gcp_handler '{"message":"test alert","severity":"high"}'
```

Returns the full incident report JSON — useful for debugging before deploying.

---

## Why This Stands Out

1. **Multi-agent architecture** — Shows you understand agent orchestration beyond single-call patterns
2. **Realistic domain** — Incident response is something every SRE/platform team deals with daily
3. **Production-ready structure** — Config, clients, prompts, CLI, tests all follow the same patterns as shipping code
4. **Demo mode works out of the box** — Recruiters can run it without any setup or API keys
5. **Extensible design** — Easy to show how you'd add real GCP integrations

---

Built by [Clinton Almeida](https://github.com/clinton-almeida-s) — GCP Platform Engineer specializing in FinOps, infrastructure automation, and agentic AI systems.
