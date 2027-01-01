# EnterpriseOS AI — Member 1 Orchestration Runtime

This package contains the Member 1 AI orchestration milestones. It runs a deterministic, credential-free mock workflow locally and is designed for later integration with Member 2's FastAPI, persistence, authentication, and checkpointer layer.

## Current workflow capabilities

- Project Manager decomposes a business objective into a validated dependency-aware plan.
- The registry capability-matches tasks to approved domain specialists.
- Specialist nodes receive task-scoped context and produce validated structured results.
- Specialists and QA exchange typed operational messages.
- QA returns APPROVED, REJECTED, or ESCALATED outcomes.
- Rejected work returns to its assigned specialist with actionable feedback.
- Autonomous revisions are enforced in state with a maximum of three per task.
- Provider calls have configurable timeout, retry, and total-call limits.
- A bounded communication ledger limits clarification/disagreement rounds to two per issue.
- The graph stops on completion or escalation and emits operational events.

## Explicit demo boundary

The default CLI runs **mock multi-agent execution and QA**. It does not call a live LLM, access external tools, persist application-domain records, expose FastAPI endpoints, stream SSE, or process human approvals. Evidence arrays are empty unless a future approved provider supplies real evidence.

The planning-only Phase 1 boundary remains available with `--plan-only`.

## Requirements

- Python 3.12 or newer.
- A virtual environment is recommended.
- No API keys or external service credentials are required for the local mock workflow.

## Setup

From the repository root:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-ai-dev.txt
```

On Windows PowerShell, activate with:

```powershell
.venv\Scripts\Activate.ps1
```

## Runtime configuration

The default provider is `mock`. It can be set explicitly:

```bash
export ENTERPRISEOS_AI_PROVIDER=mock
```

Phase 1/2 intentionally rejects provider values it does not implement. Do not place API keys in source files or commit local secret files. Live provider integration must follow its separately agreed provider/security contract.

## Run the complete local mock workflow

```bash
python -m scripts.run_enterprise --objective "Prepare a comprehensive data privacy policy for a new technology startup."
```

The report identifies `runtime_mode: LOCAL_MOCK` and `execution_scope: MOCK_MULTI_AGENT_EXECUTION_AND_QA`. A successful run should complete all planned tasks with QA approvals.

## Run planning only (Phase 1 boundary)

```bash
python -m scripts.run_enterprise --plan-only --objective "Prepare a comprehensive data privacy policy for a new technology startup."
```

The report identifies `execution_scope: PLANNING_AND_ASSIGNMENT_ONLY` and stops at `READY_FOR_EXECUTION`.

## Quality checks

```bash
ruff check app scripts tests
ruff format --check app scripts tests
python -m pytest -q
python -m pip check
```

## Package boundaries

- `app/agents/`: registered agent definitions, specialized prompts, and task-scoped context building.
- `app/models/`: validated AI-domain, task-lifecycle (`TaskStatus`, `transition_task_status`), task-result, execution-budget, `WorkflowEvent`, `ErrorContext`, and QA contracts.
- `app/orchestration/`: graph state (`build_initial_state`, `build_backend_initial_state`, `validate_runtime_identities`), planning nodes, plan validation, specialist/QA execution, retry/sanitization helpers, revision and escalation routing.
- `app/providers/`: planning/specialist/QA provider protocols (`PlanningProvider`, `SpecialistExecutionProvider`, `QAReviewProvider`) and fail-closed deterministic mock providers.
- `app/communication/`: canonical 12-type message models and bounded clarification/disagreement coordination (max 2 rounds per issue).
- `app/tools/`: metadata-only allowlisted tool registry; execution adapters are deferred.
- `tests/`: deterministic unit, context-isolation, communication, identity, provider retry, revision-budget, checkpoint-isolation, and direct graph integration tests.

Member 2 owns FastAPI transport, database migrations/repositories, authentication/RLS, application persistence, and production SSE/checkpointer integration. Member 1's `create_enterprise_graph(checkpointer=..., config=...)` accepts an injected checkpointer and runtime providers; this package does not create database connections or manage checkpoint tables.

## Integration contracts and G2 documentation

- `../docs/contracts/P2_TASK_AND_EXECUTION_CONTRACT.md`: task lifecycle, priority, message types, and identifier ownership.
- `../docs/contracts/P2_WORKFLOW_EVENT_CONTRACT.md`: `WorkflowEvent` envelope, sequence ownership, UTC format, and success/failure examples.
- `../docs/integration/MEMBER_2_GRAPH_ADAPTER.md`: FastAPI graph adapter pattern, provider injection, state-based dependencies, and additive SQL proposals.
- `../docs/integration/P2_SERIALIZATION_EXAMPLES.md`: verified JSON serialization outputs across success, revision, escalation, and provider failure paths.
