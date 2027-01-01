# Member 2 Graph Adapter & Runtime Integration Contract

**Owner:** Member 1 — AI & Multi-Agent Orchestration Lead (AI interface)  
**Target Consumer:** Member 2 — Backend & Infrastructure Lead (`app/integrations/langgraph/`)  
**Scope:** P2 runtime integration boundary (FastAPI adapter without LangGraph duplication)

---

## 1. Graph Factory Signature & Provider Injection

```python
from app.orchestration.graph import create_enterprise_graph

graph = create_enterprise_graph(
    checkpointer=checkpointer,               # LangGraph BaseCheckpointSaver (e.g. InMemorySaver or PostgresSaver)
    config=runtime_config,                   # Optional LangGraph RunnableConfig (e.g. {"recursion_limit": 50})
    registry=registry,                       # Optional AgentRegistry (defaults to build_default_registry())
    provider=planning_provider,              # Optional PlanningProvider (defaults via AIRuntimeSettings, fail-closed)
    specialist_provider=specialist_provider, # Optional SpecialistExecutionProvider (defaults via AIRuntimeSettings)
    qa_provider=qa_provider,                 # Optional independent QAReviewProvider (defaults to specialist_provider if review-capable, else runtime QA provider)
    execute_specialists=True,                # False retains P1 planning-only READY_FOR_EXECUTION boundary
)
```

### Responsibility Split

- **Planning (`PlanningProvider`):** `generate_plan(request: PlanningRequest) -> ProjectPlan`
- **Domain Experts (`SpecialistExecutionProvider`):** `execute_task(agent, task, context) -> AgentTaskResult`
- **Independent QA/Compliance (`QAReviewProvider`):** `review_task(reviewer, task, result, review_criteria) -> QAReview`
- **Unified Mock Convenience:** `MockSpecialistRuntimeProvider` implements both `SpecialistExecutionProvider` and `QAReviewProvider` (`SpecialistRuntimeProvider` protocol). Production adapters can inject a separate `qa_provider` so QA remains independent from Domain Experts.
- **Fail-Closed Default Runtime:** When `provider`, `specialist_provider`, or `qa_provider` is `None`, `create_enterprise_graph` resolves via `AIRuntimeSettings.from_environment()`. Any unsupported `ENTERPRISEOS_AI_PROVIDER` value raises `ValueError` immediately at graph construction rather than falling back to mock silently.

---

## 2. Trusted Context & Graph Invocation Pattern

Member 2 constructs initial state using **`build_backend_initial_state`** (which forbids omitted/auto-generated project/execution/thread IDs):

```python
from app.models.workflow import ExecutionBudget
from app.orchestration.state import build_backend_initial_state

initial_state = build_backend_initial_state(
    organization_id=org_id,          # Authenticated X-Organization-ID verified against membership
    project_id=project.id,           # Persisted projects.id
    execution_id=project.execution_id, # Persisted execution UUID
    thread_id=backend_thread_id,     # Server-owned checkpoint thread UUID (never client-supplied)
    objective=project.description,   # Project objective text
    constraints=project.constraints, # list[str]
    context_references=[],
    execution_budget=ExecutionBudget(),
)

run_config = {"configurable": {"thread_id": initial_state["thread_id"]}}
```

### Async Streaming / Execution Pattern

Member 2's `ExecutionService` should invoke the graph inside a background async worker decoupled from HTTP/SSE client lifetimes:

```python
async for update in graph.astream(initial_state, config=run_config, stream_mode="updates"):
    for node_name, node_delta in update.items():
        # Persist node_delta["tasks"], node_delta["agent_assignments"],
        # node_delta["messages"], node_delta["qa_results"],
        # node_delta["workflow_events"] (allocating authoritative DB project sequence)
        ...

final_snapshot = await graph.aget_state(run_config)
```

---

## 3. Graph Entry Validation & Failure Representation

1. **Identity & Thread Consistency:** `project_manager_node` validates `organization_id`, `project_id`, `execution_id`, and `thread_id` (UUID format, pairwise distinctness, and exact match with `run_config["configurable"]["thread_id"]` when provided). Invalid inputs fail closed with `workflow_status="FAILED"`, `current_stage="INTAKE_REJECTED"`, and `error_context.code="INVALID_EXECUTION_IDENTITY"`.
2. **Planning Failures:** Provider timeouts, invalid plan schemas, and budget exhaustion during planning transition to `workflow_status="FAILED"`, `current_stage="PLAN_FAILED"`, sanitized `error_context.code="PLANNING_PROVIDER_FAILED"`, and a `workflow.error` event.
3. **Execution / QA Failures & Escalations:** Specialist/QA timeouts, retry exhaustion, call-budget exhaustion, malformed outputs, QA `ESCALATED` verdicts, and hitting `max_revisions_per_task == 3` transition the active task to `TaskStatus.BLOCKED`, set `workflow_status="ESCALATED"`, `current_stage="EXECUTION_ESCALATED"`, populate sanitized `ErrorContext` (`code`, `summary`, `category`, `retryable`), and emit `task.execution_escalated` / `workflow.escalated`.
4. **Sanitization Guarantee:** `app/orchestration/events.py` scrubs bearer tokens/API keys and suppresses raw third-party exception dumps from `error_context["summary"]` and `agent_messages`.

---

## 4. State-Based Dependency Mechanism (Pre-Join-Table)

Before Member 2 introduces the `task_dependencies(project_id, task_id, depends_on_id)` relational table (`Day-2-Design.md` §1):

1. `PlannedTask.dependencies` carries upstream task IDs (`list[str]`, e.g., `["task_001"]`).
2. `validate_and_assign_plan` rejects unknown dependencies, self-dependencies, and cycles, then orders `EnterpriseState["tasks"]` topologically (`execution_order`).
3. Tasks with `dependencies == []` start `READY` (and `task_001` transitions to `ASSIGNED` in `task_dispatcher_node`); dependent tasks stay `BACKLOG` until upstream tasks reach `COMPLETED`.
4. `build_task_scoped_context` filters `EnterpriseState["task_results"]` by `result["task_id"] in set(task.dependencies)` so specialists receive **only** approved outputs of declared upstream tasks.
5. When `advance_task_node` marks `task_k` `COMPLETED`, downstream tasks whose dependencies are all `COMPLETED` transition `BACKLOG -> READY -> ASSIGNED`.

**Future Join-Table Alignment:** Member 2 can persist `PlannedTask.dependencies` into `task_dependencies` during `plan_validation` / `task_dispatcher` persistence and rehydrate `PlannedTask.dependencies` from `task_dependencies` when constructing resumed or inspection views.

---

## 5. Additive Database Alignment Proposals for Member 2 (Unapplied)

Member 1 has **not** modified `backend/supabase/migrations/20270101000100_workspace.sql`. The following additive proposals require team agreement (`G0` conformance review) before P3:

1. **Task & Agent Slug Correlation:** Add `agent_key text unique` (per `organization_id`) on `public.agents` and `task_key text` on `public.tasks` (unique per `project_id`) so semantic IDs (`research_analyst`, `task_001`) map cleanly to PostgreSQL `uuid` primary keys.
2. **Task Status Constraint:** Align `public.tasks.status` with the frozen canonical `TaskStatus` decision (`docs/contracts/P2_TASK_AND_EXECUTION_CONTRACT.md` §2.4).
3. **Priority Constraint:** Align `public.tasks.priority` with the ratified priority vocabulary (`CRITICAL` vs `URGENT`, `MEDIUM` vs `normal`, casing).
