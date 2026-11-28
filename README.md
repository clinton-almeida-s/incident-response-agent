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

## Sample Alert

The built-in demo simulates a realistic GCP incident:

> *"High error rate detected in payment-api service. 5xx errors spiked to 15% over the last 10 minutes on us-central1."*

Expected output includes:
- **Data queries** for Cloud Logging and Monitoring
- **Severity classification** (P1) with root cause hypotheses
- **Remediation steps** with exact `gcloud` commands and rollback plans
- **Post-mortem template** and communication drafts

## Testing

```bash
python -m pytest tests/ -v
# 9 tests covering:
#   - Each agent's prompt construction and output structure
#   - Orchestrator pipeline coordination
#   - Error handling (no providers configured)
#   - CLI command execution
```

## Extending This

- **Add real GCP integration**: Connect `DataCollectorAgent` to actual Cloud Logging/Monitoring APIs using `google-cloud-logging` and `google-cloud-monitoring`
- **Add Slack/Teams notification agent**: New stage that formats and sends the communication draft
- **Multi-cloud support**: Abstract alert format to work with AWS CloudWatch and Azure Monitor alerts
- **Web dashboard**: Streamlit app showing incident timeline and agent reasoning

## Why This Stands Out

1. **Multi-agent architecture** — Shows you understand agent orchestration beyond single-call patterns
2. **Realistic domain** — Incident response is something every SRE/platform team deals with daily
3. **Production-ready structure** — Config, clients, prompts, CLI, tests all follow the same patterns as shipping code
4. **Demo mode works out of the box** — Recruiters can run it without any setup or API keys
5. **Extensible design** — Easy to show how you'd add real GCP integrations

---

Built by [Clinton Almeida](https://github.com/clinton-almeida-s) — GCP Platform Engineer specializing in FinOps, infrastructure automation, and agentic AI systems.
