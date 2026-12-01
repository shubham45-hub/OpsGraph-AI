# OpsGraph AI

### Agentic AI-Powered Production Support & Incident Management Platform

`Python` `LangGraph` `LangChain` `FastAPI` `React` `Ollama` `SQLite` `Docker` `Prometheus`

## Overview

OpsGraph AI is a local-first, multi-agent AI platform designed to assist IT production support teams in detecting, investigating, analyzing and managing application incidents.

The platform combines Large Language Models, Retrieval-Augmented Generation, deterministic monitoring tools and human-supervised workflows to generate evidence-grounded root cause analyses and propose recovery strategies.

OpsGraph AI is designed to operate using lightweight, locally hosted AI models without requiring paid LLM APIs.

## Problem Statement

Traditional production support workflows often require engineers to manually analyze application logs, investigate system metrics, search historical incidents, consult technical runbooks and prepare root cause analysis reports.

OpsGraph AI addresses these challenges through coordinated AI agents, persistent investigation workflows and controlled remediation planning.

## Key Features

- Multi-agent incident investigation using LangGraph.
- Automated incident detection and priority classification.
- Log analysis and system resource monitoring.
- Evidence-grounded root cause analysis.
- RAG-based retrieval of historical incidents and technical runbooks.
- Persistent workflow checkpoints using SQLite.
- Human-in-the-Loop approval and rejection workflows.
- Safe, simulated remediation and rollback.
- Real-time investigation progress using Server-Sent Events.
- JWT authentication and role-based access control.
- Interactive React incident management dashboard.
- Structured logging and Prometheus metrics.
- Agent execution tracing and LLM performance monitoring.
- Docker-based local deployment.
- Automated backend and frontend testing.

## Technology Stack

| Layer | Technology |
|---|---|
| Artificial Intelligence | Ollama, Qwen3 4B |
| Agent Orchestration | LangGraph, LangChain |
| Embeddings | all-minilm |
| Backend | Python, FastAPI |
| Frontend | React, Vite, Tailwind CSS, Recharts |
| Database | SQLite |
| Authentication | JWT, Argon2, RBAC |
| Monitoring | Prometheus, psutil |
| Deployment | Docker, Docker Compose, Nginx |
| Testing | Pytest, Vitest |
| Continuous Integration | GitHub Actions |

## System Workflow

1. An incident is registered with application logs.
2. Detection and triage agents classify the incident.
3. Investigation agents collect logs, system metrics and knowledge base evidence.
4. The RCA agent generates a structured root cause analysis.
5. Evidence validation checks the generated analysis.
6. A remediation plan is proposed when sufficient evidence is available.
7. An authorized human approves, rejects or requests revisions.
8. Approved remediation actions are simulated.
9. Recovery verification and audit logging record the outcome.

## Phase 13B cloud demo

See [the Phase 13B migration and deployment guide](docs/PHASE-13B.md) for the PostgreSQL schema, hosted demo setup, free-tier limits and local verification steps.

## Getting Started

### Prerequisites

- Docker Desktop
- Docker Compose
- Git
- Approximately 16 GB RAM recommended
- Internet access for initial dependency and model downloads

### Installation

Clone the repository using its GitHub URL.

    git clone YOUR_REPOSITORY_URL
    cd OpsGraph-AI

Create the required environment configuration from the example environment file.

Configure a secure JWT secret and the appropriate local model tags.

Build and start the application.

    docker compose up --build -d

Download the required Ollama models if they are not already installed.

    docker compose exec ollama ollama pull qwen3:4b
    docker compose exec ollama ollama pull all-minilm

Verify container status.

    docker compose ps

## Application Access

| Service | URL |
|---|---|
| Application | http://localhost:8080 |
| Observability Dashboard | http://localhost:8080/observability |
| Prometheus | http://localhost:9090 |

## Security

OpsGraph AI uses password hashing, JWT authentication, role-based access control, restricted remediation actions and audit logging.

AI-generated remediation plans require human approval. Remediation execution is simulation-only and does not modify real production infrastructure.

## Testing

Backend:

    python -m pytest

Frontend:

    npm run test:run

## Documentation

- System Architecture: docs/architecture.md
- LangGraph Workflow: docs/langgraph-workflow.md
- Database Schema: docs/database-schema.md
- API Reference: docs/api-reference.md
- Installation Guide: docs/installation.md
- Security: docs/security.md
- Performance: docs/performance.md
- Demo Scenarios: docs/demo-scenarios.md

## Limitations

- Local inference performance depends on available hardware.
- AI-generated root cause analyses may contain inaccuracies.
- SQLite is intended for lightweight, single-instance deployments.
- System monitoring inside Docker may reflect the container or Linux VM environment.
- Remediation is simulated and is not intended for unattended production execution.

## Future Enhancements

- OpenTelemetry distributed tracing.
- PostgreSQL support for larger deployments.
- Enterprise identity provider integration.
- Additional monitoring and ticketing integrations.
- Advanced retrieval evaluation and reranking.

## License

See the LICENSE file for licensing information.

## Author

SHUBHAM KUMAR

Built as an educational Agentic AI and full-stack engineering project.