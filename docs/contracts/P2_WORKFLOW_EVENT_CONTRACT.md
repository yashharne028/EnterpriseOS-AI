# P2 Workflow Event Contract & Wire Envelope Analysis

**Owner:** Member 1 — AI & Multi-Agent Orchestration Lead  
**Audience:** Members 1, 2, 3, and 4  
**Status:** Member 1 internal `WorkflowEvent` schema validated and standardized. Member 2 proposes an external `id` + `type` envelope; final wire mapping, event names and replay identity remain pending Members 1, 3 and 4 confirmation.

---

## 1. Emitted Event Envelope in Member 1

All graph nodes in `app/orchestration/nodes.py` and `app/orchestration/execution.py` emit events through a single shared constructor `build_workflow_event(...)` backed by `WorkflowEvent` in `backend/app/models/workflow.py`:

| Field | Type | Required / Nullable | Format & Semantics |
|---|---|---|---|
| `event_id` | UUID v4 string | Required | Unique identifier for deduplication (`SSE id` candidate) |
| `sequence` | Integer (`>= 1`) | Required | **Execution-local** monotonic counter inside standalone graph runs. Member 2 owns authoritative project-scoped persistence `sequence` |
| `organization_id` | UUID v4 string | Required | Trusted tenant boundary |
| `project_id` | UUID v4 string | Required | Project identifier |
| `execution_id` | UUID v4 string | Required | Run identifier |
| `task_id` | String or `null` | Nullable | `null` on project-level events (`project.planning_started`, `project.plan_created`); slug on task/QA events |
| `agent_id` | String or `null` | Nullable | `null` when emitted at workflow/plan boundary; agent slug on agent/QA events |
| `type` | Dotted string (`^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$`) | Required | Event category discriminator |
| `occurred_at` | UTC ISO-8601 (`Z`) | Required | Generated via `datetime.now(UTC)`, serialized by Pydantic as `YYYY-MM-DDTHH:MM:SS.ffffffZ` |
| `schema_version` | Integer (`>= 1`) | Required (`1`) | Event schema version |
| `payload` | JSON object | Required (`{}`) | Strictly JSON-serializable operational metadata; never secrets or chain-of-thought |

### 1.1 Event Types Currently Emitted by Member 1

- `project.planning_started` (`task_id=null`, `agent_id=null`)
- `project.plan_created` (`task_id=null`, `agent_id=null`)
- `task.created` (`task_id`, `agent_id=null`)
- `task.assigned` (`task_id`, `agent_id`)
- `agent.task_completed` (`task_id`, `agent_id`)
- `qa.review_completed` (`task_id`, `agent_id`, `payload.verdict` in `{APPROVED, REJECTED, ESCALATED}`)
- `task.revision_requested` (`task_id`, `agent_id`)
- `task.approved` (`task_id`, `agent_id`)
- `task.execution_escalated` (`task_id`, `agent_id`)
- `workflow.completed` (`task_id` of final task, `agent_id=null`)
- `workflow.escalated` (`task_id`, `agent_id`)
- `workflow.error` (`task_id=null`, `agent_id=null`)

---

## 2. Comparison Against Master Architecture, Member 2 Design & Frontend Brief

| Aspect | Master Arch §11 & Brief v1.1 §17 | Member 2 `Day-2-Design.md` §2 & §4 | Member 1 Current `WorkflowEvent` | Status |
|---|---|---|---|---|
| Primary event ID key | `id` | `event_id` | `event_id` internally | **Member 2 proposes external `id`; pending M1/M3/M4 confirmation** |
| Event type key | `type` | `event_type` | `type` internally | **Member 2 proposes external `type`; pending M1/M3/M4 confirmation** |
| `execution_id` on SSE wire | Present | Omitted from §4 SSE JSON example | Present | **DECISION REQUIRED — TEAM AGREEMENT** |
| `schema_version` on SSE wire | Present | Omitted from §4 SSE JSON example | Present (`1`) | **DECISION REQUIRED — TEAM AGREEMENT** |
| `sequence` on SSE wire | Present | Stored in DB (`Unique (project_id, sequence)`); `Last-Event-ID` resolves to it | Execution-local `1..N` in standalone mode | **Ownership defined (§3)** |
| QA event granularity | `qa.started`, `qa.approved`, `qa.rejected` (M1 Spec §14) / `qa.review_*` (Brief §18) | Not itemized in Day-2 | `qa.review_completed` with `payload.verdict` | **DECISION REQUIRED — TEAM AGREEMENT** |

The local G0 freeze file marks G0-06 as ratified but does not reproduce the exact field-level value. Member 2 now proposes external `id` + `type`. Member 1 retains the current internal Pydantic field names until Members 1, 3 and 4 confirm the proposal; Member 2 owns the eventual persistence/SSE adapter mapping.

---

## 3. Identifier, Timestamp, Sequence & Retry Semantics

1. **Identifier ownership:**
   - `organization_id`, `project_id`, `execution_id`, `thread_id`: issued and authenticated by **Member 2**.
   - `event_id`: generated per emitted orchestration event for idempotency/deduplication (`SSE id` / `Last-Event-ID` cursor).
2. **Timestamp format:**
   - Both `AgentMessage.timestamp` and `WorkflowEvent.occurred_at` serialize as **UTC ISO-8601 with `Z` suffix** (`2027-01-01T18:28:26.181906Z`).
3. **Sequence allocation ownership:**
   - **Standalone graph / CLI:** `WorkflowEvent.sequence` increments `1, 2, ..., N` within the execution's `workflow_events` list.
   - **Production persistence (Member 2):** Member 1 does **not** allocate database sequences across executions or projects. When Member 2 persists events into `workflow_events` (`Unique (project_id, sequence)`), Member 2 assigns the authoritative project-scoped sequence in the database transaction before broadcasting to SSE subscribers.
4. **Event identity across retries:**
   - **Provider-level retries (`invoke_with_retry`):** Retries execute *inside* a single graph node (`project_manager`, specialist, or `qa_review`). Intermediate failed provider attempts do **not** emit duplicate domain events; only the terminal outcome of the node emits a single `WorkflowEvent` recording `payload.provider_attempts`.
   - **Delivery deduplication vs. execution replay:** A unique event ID can deduplicate repeated delivery of the **same already-emitted envelope**. It does not guarantee a stable ID if an uncheckpointed graph node is re-executed; a new execution of that node can generate a new UUID for the same logical operation. Therefore event-ID uniqueness alone is not an exactly-once replay guarantee. Before production SSE, Member 2 owns documenting and implementing the durable replay identity/ordering strategy at the persistence/checkpoint boundary.

---

## 4. Serialized Event Examples (Actual Verified Output)

### 4.1 Successful Execution (`workflow.completed` & `qa.review_completed`)

```json
[
  {
    "event_id": "eda26e40-8756-4def-8310-439181abf43d",
    "sequence": 16,
    "organization_id": "11111111-1111-4111-8111-111111111111",
    "project_id": "22222222-2222-4222-8222-222222222222",
    "execution_id": "33333333-3333-4333-8333-333333333301",
    "task_id": "task_003",
    "agent_id": "qa_compliance_officer",
    "type": "qa.review_completed",
    "occurred_at": "2027-01-01T18:28:26.181479Z",
    "schema_version": 1,
    "payload": {
      "verdict": "APPROVED",
      "provider_attempts": 1
    }
  },
  {
    "event_id": "d5a24cc7-a5de-41b1-bb5a-a90dac49ba7a",
    "sequence": 17,
    "organization_id": "11111111-1111-4111-8111-111111111111",
    "project_id": "22222222-2222-4222-8222-222222222222",
    "execution_id": "33333333-3333-4333-8333-333333333301",
    "task_id": "task_003",
    "agent_id": null,
    "type": "workflow.completed",
    "occurred_at": "2027-01-01T18:28:26.181906Z",
    "schema_version": 1,
    "payload": {
      "approved_task_count": 3
    }
  }
]
```

### 4.2 Provider Failure & Escalation (`task.execution_escalated` & `workflow.escalated`)

```json
[
  {
    "event_id": "5b3773d0-dfb0-475f-8fdf-f2b5a3d2abaf",
    "sequence": 9,
    "organization_id": "11111111-1111-4111-8111-111111111111",
    "project_id": "22222222-2222-4222-8222-222222222222",
    "execution_id": "33333333-3333-4333-8333-333333333304",
    "task_id": "task_001",
    "agent_id": "research_analyst",
    "type": "task.execution_escalated",
    "occurred_at": "2027-01-01T18:28:26.246559Z",
    "schema_version": 1,
    "payload": {
      "error_code": "SPECIALIST_PROVIDER_FAILED",
      "attempts": 3
    }
  },
  {
    "event_id": "946ed5bb-38ce-4159-b1ce-045400c117d7",
    "sequence": 10,
    "organization_id": "11111111-1111-4111-8111-111111111111",
    "project_id": "22222222-2222-4222-8222-222222222222",
    "execution_id": "33333333-3333-4333-8333-333333333304",
    "task_id": "task_001",
    "agent_id": "project_manager",
    "type": "workflow.escalated",
    "occurred_at": "2027-01-01T18:28:26.247012Z",
    "schema_version": 1,
    "payload": {
      "reason": "Specialist execution (research_analyst) failed after 3 bounded attempt(s): Specialist execution (research_analyst) timed out before receiving a valid response.",
      "revision_count": 0
    }
  }
]
```
