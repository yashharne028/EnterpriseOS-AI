# P2 Task, Execution, Priority, Message & Identity Contract Analysis

**Owner:** Member 1 — AI & Multi-Agent Orchestration Lead  
**Audience:** Members 1, 2, 3, and 4  
**Authority baseline:** `docs/governance/PHASE_0_CONTRACT_FREEZE.md`, Master System Architecture v1.0, and Member 2's remote branches (`origin/feature/database-architecture`, `origin/feature/database-migrations`)  
**Status:** Remediation documented; items marked `DECISION REQUIRED — TEAM AGREEMENT` require cross-member confirmation before P3 integration.

---

## 1. Authority & Non-Invention Rule

`docs/governance/PHASE_0_CONTRACT_FREEZE.md` records that P0/G0 passed on 2027-01-01, while explicitly noting that the detailed ratified field-level decision log was not reproduced inside that file. Member 2's `backend/docs/Day-2-Design.md`, `backend/docs/Sprint-1-OpenAPI.yaml`, and `backend/supabase/migrations/20270101000100_workspace.sql` exist on `origin/feature/database-migrations` as Sprint 1 backend proposals / initial schema.

Where `PHASE_0_CONTRACT_FREEZE.md` §5 and Master System Architecture v1.0 §9.5 agree, Member 1 aligns directly with that baseline. Where Member 2's SQL/OpenAPI conflicts with Master Architecture v1.0 and no G0 ratified tie-breaker exists in the repository, Member 1 does **not** invent a decision and flags **`DECISION REQUIRED — TEAM AGREEMENT`**.

### 1.1 Member 2 proposals after independent G2 review (2027-01-02)

Member 2 independently verified PR #2 at `67aed306de11f75342ff7d227c9b14b3b21f6418` and proposed the following shared resolutions. These are **proposals for Members 1–4 to confirm**, not yet a ratified replacement for the unavailable field-level G0 decision record:

| Contract area | Member 2 proposal | Required confirmation |
|---|---|---|
| Task lifecycle | Adopt the canonical 10-state lifecycle already implemented by Member 1. Preserve distinct states; reconcile SQL/OpenAPI through an explicit adapter and, if approved, a later additive migration. | Members 1, 3 and 4 confirm that the state set and transitions satisfy execution and client workflows; Member 2 owns SQL/API mapping. |
| Task priority | `LOW`, `MEDIUM`, `HIGH`, `URGENT` (uppercase wire values). This implies `MEDIUM` maps to the existing SQL `normal` value only at an explicitly defined persistence boundary, not by changing semantic meaning silently. | Members 1, 3 and 4 confirm enum names and consumer rendering/ordering; Member 2 confirms DB/API mapping. |
| External workflow event envelope | Use `id` and `type`; retain `execution_id`, `organization_id`, `project_id`, `task_id`, `agent_id`, `sequence`, `occurred_at`, `schema_version`, and `payload`. | Members 1, 3 and 4 confirm field names, nullable behavior, event names and client decoding; Member 2 confirms SSE/persistence mapping. |
| Task and agent identity | Preserve semantic task/agent keys inside orchestration; map to database UUID primary keys using project-scoped `task_key` and organization-scoped `agent_key`. | Members 1, 3 and 4 confirm client-facing identifiers and dependency/assignment references; Member 2 owns persistence mapping. |

Do not change enum values or external serialization based solely on this proposal. Record explicit confirmation or a concrete counterproposal from each affected member before treating these choices as frozen.

---

## 2. Finding A — Task Lifecycle vs. Execution Lifecycle

### 2.1 Lifecycle Separation

| Concept | Field in `EnterpriseState` / Models | Owning Layer | Purpose |
|---|---|---|---|
| **Project lifecycle** | Member 2 `projects.status` (`queued`, `planning`, `running`, `awaiting_approval`, `escalated`, `completed`, `failed`, `cancelled`) | Member 2 DB / API | Long-lived business project state across one or more runs |
| **Execution lifecycle** | `EnterpriseState["workflow_status"]` (`ExecutionStatus`) | Member 1 Graph / Member 2 `project_executions` | Status of one LangGraph execution run (`thread_id`) |
| **Execution stage** | `EnterpriseState["current_stage"]` (`str`) | Member 1 Graph | Fine-grained operational step inside the graph (`INTAKE`, `PLAN_VALIDATION`, `READY_FOR_EXECUTION`, `SPECIALIST_EXECUTION`, `QA_REVIEW`, `TASK_REVISION`, `WORKFLOW_COMPLETED`, `EXECUTION_ESCALATED`, `INTAKE_REJECTED`, `PLAN_REJECTED`, `PLAN_FAILED`) |
| **Task lifecycle** | `PlannedTask.status` (`TaskStatus`) | Member 1 Graph / Member 2 `tasks.status` | Lifecycle of an individual `PlannedTask` |

`READY_FOR_EXECUTION` is strictly an **execution stage** (`current_stage == "READY_FOR_EXECUTION"` during `--plan-only`), **not** an `ExecutionStatus` (`workflow_status == "RUNNING"`).

### 2.2 Value-by-Value Comparison: TaskStatus

| Master Arch §9.5 & `PHASE_0` §5 (Implemented in `app/models/workflow.py`) | Member 2 SQL & `Sprint-1-OpenAPI.yaml` | Semantic Analysis | Resolution / Status |
|---|---|---|---|
| `BACKLOG` | *(collapsed into `pending`)* | Planned task whose dependencies are not yet satisfied | Implemented in `TaskStatus`; **DECISION REQUIRED — TEAM AGREEMENT** vs SQL `'pending'` |
| `READY` | *(collapsed into `pending`)* | Dependencies satisfied; ready for agent assignment | Implemented in `TaskStatus`; note Brief v1.1 §17 omits `READY` |
| `ASSIGNED` | *(collapsed into `pending`)* | Agent matched and assigned (`AgentAssignment` created), execution not yet started | Implemented in `TaskStatus`; SQL loses distinction between unscheduled, dependency-ready, and assigned |
| `IN_PROGRESS` | `in_progress` | Specialist is actively executing task | Equivalent semantics; casing differs (`UPPER` vs `lower`) |
| `WAITING` | *(absent)* | Paused awaiting clarification response or external/human input (not blocked by failure) | Implemented in `TaskStatus` |
| `BLOCKED` | `blocked` | Cannot continue without resolution (routing failure, provider exhaustion, QA escalation, revision cap) | Equivalent semantics; casing differs |
| `IN_REVIEW` | `in_review` | Specialist handed off structured result to QA/Compliance Officer | Equivalent semantics; casing differs |
| `REVISION_REQUIRED` | `revision_requested` | QA returned `REJECTED` with actionable instructions (`revision_count < 3`) | Equivalent meaning; **name & casing differ** |
| *(modeled as `TaskStatus.BLOCKED` + `ExecutionStatus.ESCALATED` + `QAVerdict.ESCALATED`)* | `escalated` | SQL puts execution/QA escalation directly on `tasks.status` | **DECISION REQUIRED — TEAM AGREEMENT**: keep escalation on `ExecutionStatus`/`QAVerdict` + `TaskStatus.BLOCKED`, or add `ESCALATED` to `TaskStatus` |
| *(modeled as `ExecutionStatus.FAILED` + `ErrorContext`)* | `failed` | SQL puts unrecoverable execution failure directly on `tasks.status` | **DECISION REQUIRED — TEAM AGREEMENT**: keep `FAILED` on `ExecutionStatus`, or add `FAILED` to `TaskStatus` |
| `COMPLETED` | `completed` | QA approved task result | Equivalent semantics; casing differs |
| `CANCELLED` | *(absent from `tasks.status`)* | Task cancelled before completion | Implemented in `TaskStatus`; absent from `20270101000100_workspace.sql` |

### 2.3 Implemented Task Transitions (Enforced in Python State)

`transition_task_status(current, target)` in `backend/app/models/workflow.py` enforces:

- `BACKLOG` -> `READY`, `BLOCKED`, `CANCELLED`
- `READY` -> `ASSIGNED`, `BLOCKED`, `CANCELLED`
- `ASSIGNED` -> `IN_PROGRESS`, `BLOCKED`, `CANCELLED`
- `IN_PROGRESS` -> `WAITING`, `BLOCKED`, `IN_REVIEW`, `CANCELLED`
- `WAITING` -> `IN_PROGRESS`, `BLOCKED`, `CANCELLED`
- `BLOCKED` -> `READY`, `ASSIGNED`, `IN_PROGRESS`, `CANCELLED`
- `IN_REVIEW` -> `COMPLETED`, `REVISION_REQUIRED`, `BLOCKED`, `CANCELLED`
- `REVISION_REQUIRED` -> `IN_PROGRESS`, `BLOCKED`, `CANCELLED`
- `COMPLETED` / `CANCELLED` -> terminal (no outbound transitions)

### 2.4 Non-Lossy Adapter Mapping & Additive SQL Proposal for Member 2

Member 1 has **not** altered Member 2's `20270101000100_workspace.sql`. If the team keeps `tasks.status` lowercase in SQL while adopting the canonical 10-state model, Member 2 would apply an **additive migration** in P3:

```sql
-- PROPOSED ONLY (DECISION REQUIRED — TEAM AGREEMENT): Do not apply without team freeze.
-- Aligns tasks.status CHECK constraint with canonical TaskStatus and adds task_key slug mapping.
alter table public.tasks
  drop constraint if exists tasks_status_check,
  add constraint tasks_status_check check (
    status in (
      'backlog','ready','assigned','in_progress','waiting',
      'blocked','in_review','revision_required','completed','cancelled'
    )
  );
```

Until that decision is ratified, `Member 2`'s adapter can project `TaskStatus` -> current SQL `tasks.status` **only for temporary persistence** (`BACKLOG`/`READY`/`ASSIGNED` -> `'pending'`, `WAITING` -> `'blocked'`, `REVISION_REQUIRED` -> `'revision_requested'`, `BLOCKED` + escalation -> `'escalated'`), while preserving the full `TaskStatus` inside LangGraph checkpoints. Because projecting 3 pre-work states into `'pending'` is lossy, `DECISION REQUIRED — TEAM AGREEMENT` remains open.

---

## 3. Finding C — Priority & Canonical Message Types

### 3.1 Priority Comparison (Member 2 proposal pending Members 1, 3 and 4 confirmation)

| Source | Enum Values |
|---|---|
| Member 1 `TaskPriority` (`app/models/workflow.py`) | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| EnterpriseOS HQ Brief v1.1 §17 (`EnterpriseTask`) | `LOW`, `MEDIUM`, `HIGH`, `URGENT` |
| Member 2 `20270101000100_workspace.sql` & `Sprint-1-OpenAPI.yaml` | `low`, `normal`, `high`, `urgent` |

Member 2 proposes the canonical vocabulary `LOW`, `MEDIUM`, `HIGH`, `URGENT` with uppercase wire values. This is pending confirmation by Members 1, 3 and 4. The existing SQL `normal` value must be mapped explicitly to `MEDIUM` only if that semantic mapping is accepted; do not silently collapse or rewrite stored values. Until the affected members confirm, the current implementation value `CRITICAL` remains unchanged and priority alignment is not considered complete.

### 3.2 Canonical Message Types (Resolved & Verified)

`backend/app/communication/message_models.py` (`AgentMessageType`) implements the exact 12 canonical types from `PHASE_0_CONTRACT_FREEZE.md` §5 and Master System Architecture §7.6–7.9:

`ASSIGNMENT`, `ACKNOWLEDGEMENT`, `PROGRESS`, `INFORMATION_REQUEST`, `INFORMATION_RESPONSE`, `FINDING`, `HANDOFF`, `DISAGREEMENT`, `REVIEW_FEEDBACK`, `BLOCKER`, `COMPLETION`, `ESCALATION`.

- Legacy variants (`PROGRESS_UPDATE`, `ACKNOWLEDGMENT`, `SYSTEM_ALERT`) are **not** present anywhere in Member 1's codebase and are explicitly rejected by `tests/test_tool_and_message_contracts.py`.
- Bounded clarification and disagreement rounds are enforced in Python by `BoundedConversationLedger` (`max_rounds <= 2` per `issue_id`).

---

## 4. Finding D — Execution Identity & Lifecycle Separation

### 4.1 Identifier Ownership, Format & Stage Presence

| Identifier | Type / Format | Issuing Authority | Mandatory / Optional by Stage | Responsibility |
|---|---|---|---|---|
| `organization_id` | UUID v4 string | Backend (Member 2 org/RLS context) | Mandatory at `INTAKE` and all stages | Tenant isolation boundary |
| `project_id` | UUID v4 string | Backend (Member 2 `projects.id`) | Mandatory at `INTAKE` and all stages | Business project container |
| `execution_id` | UUID v4 string | Backend (Member 2 `project_executions.id` / `projects.execution_id`) | Mandatory at `INTAKE` and all stages | Single workflow execution run |
| `thread_id` | UUID v4 string | Backend (server-owned checkpoint thread) | Mandatory at `INTAKE`; must equal `RunnableConfig["configurable"]["thread_id"]` | LangGraph checkpointer thread isolation; never client-chosen |
| `task_id` | Slug `^[a-z][a-z0-9_]{2,63}$` (currently plan-local e.g. `task_001`) | PM plan / validated by Member 1 | Absent before `PLAN_VALIDATION`; mandatory per task/execution/QA/message after dispatch | Task identity within execution plan (see §4.2 for DB UUID mapping) |
| `agent_id` | Slug `^[a-z][a-z0-9_]{2,63}$` (e.g. `research_analyst`) | `AgentRegistry` (Member 1) synced with `agents` table (Member 2) | Optional on project-level events; mandatory on task assignment/execution/QA | Registered AI employee identity |
| `assignment_id` | UUID v4 string | Generated per assignment (Member 1 local / Member 2 DB PK) | Absent before `TASK_DISPATCH`; mandatory per `AgentAssignment` | Delegation record linking task and agent |
| `event_id` | UUID v4 string | Emitted per event (Member 1) / persisted by Member 2 | Mandatory on every `WorkflowEvent` | Deduplication & SSE `id` |

### 4.2 Production Guardrails Implemented in Member 1

- `build_backend_initial_state(...)` in `app/orchestration/state.py` requires explicit, valid, pairwise-distinct UUIDs for `organization_id`, `project_id`, `execution_id`, and `thread_id` (no silent `uuid4()` fallback for production callers).
- `build_initial_state(...)` remains available for local CLI/test convenience while still enforcing UUID syntax and pairwise distinctness.
- `validate_runtime_identities(state, runnable_thread_id=...)` runs at graph entry (`project_manager_node`), rejecting malformed, missing, duplicate, or mismatched `config["configurable"]["thread_id"]` values with `workflow_status="FAILED"`, `current_stage="INTAKE_REJECTED"`, and `error_context.code="INVALID_EXECUTION_IDENTITY"`.

### 4.3 Task & Agent Identifier Shape Mismatch (`DECISION REQUIRED — TEAM AGREEMENT`)

Member 2's `20270101000100_workspace.sql` and `Sprint-1-OpenAPI.yaml` define `tasks.id`, `tasks.dependencies[]`, and `agents.id` as `UUID`, whereas Member 1's `PlannedTask.task_id` (`task_001`) and `AgentDefinition.agent_id` (`research_analyst`) are stable semantic slugs (`^[a-z][a-z0-9_]{2,63}$`).

**Member 2 proposal (pending Members 1, 3 and 4 confirmation):** Keep semantic slugs inside LangGraph planning/prompts (so plans remain human-readable and deterministic) and have Member 2's persistence adapter maintain a project-scoped `task_key <-> tasks.id (uuid)` mapping and an organization-scoped `agent_key <-> agents.id (uuid)` mapping. Any required columns or indexes must be introduced through a later additive migration approved by Member 2; no existing migration is changed here. Confirm how dependencies, assignments, messages and event references resolve across this boundary before client serialization.
