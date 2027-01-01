# Phase 2 — Agent Execution and Collaboration

**Project:** EnterpriseOS AI  
**Roadmap source of truth:** EnterpriseOS AI — Master Development Roadmap  
**Owner:** Member 1 — AI & Multi-Agent Orchestration Lead  
**Supporting owners:** Member 2 for future backend/runtime integration; Members 3 and 4 for message/task-state consumer review  
**Phase status:** In Review  
**Gate:** G2 — Multi-Agent Workflow Acceptance  
**Checkpoint:** 2027-01-01

---

## 1. Objective and boundary

Make assigned specialists perform bounded work, exchange structured messages, and pass outputs through a QA/revision loop.

This phase is implemented in Member 1's orchestration layer using deterministic mock providers. It does not implement FastAPI, PostgreSQL persistence, production checkpointing, authenticated SSE, FCM, external tool execution, live LLM providers, or human approval/resume. Those remain in later phases and Member 2's ownership area.

## 2. Phase 2 workstreams

| Workstream | Required outcome | Current implementation | Status |
|---|---|---|---|
| 2.1 Specialist execution nodes | At least two specialists with distinct prompts and task-scoped context; validated structured results | Four role-specific LangGraph nodes: Research Analyst, Legal Counsel, Technical Writer, Business Analyst. Context includes objective, constraints, acceptance criteria, and only approved results of declared dependencies. | Complete |
| 2.2 Structured communication | Canonical typed messages, acknowledgement/progress/findings/handoffs, information request/response, disagreement, blocker and escalation; no hidden chain-of-thought | Existing canonical message enum/model retained; execution nodes emit operational messages; coordinator builds linked clarification exchanges and disagreement messages; per-issue ledger caps rounds at two. | Complete |
| 2.3 QA and compliance review | Independent structured APPROVED / REJECTED / ESCALATED review and actionable feedback | QA/Compliance Officer node receives task acceptance criteria and structured result; validated `QAReview` is stored in review history. | Complete |
| 2.4 Bounded revision and routing | Rejected task returns to its assigned specialist; no more than three autonomous revisions; escalation at limit | Revision counter is stored in graph state, not model output. Revision history tags `AUTONOMOUS_QA`; fourth consecutive rejection escalates after three revisions. | Complete |
| 2.5 Failure and budget controls | Provider timeouts, bounded retries, call budgets, invalid-output handling, explicit failure/escalation paths, no unbounded loops | Provider wrapper uses configured timeout/retry/call limits; malformed outputs are retried then escalated; dependency DAG and revision/debate caps bound loops. | Complete |

## 3. Main code additions / changes

### Specialist execution and context

- `app/orchestration/execution.py`: role-specific node factory, result validation, QA review, revision routing, task advancement, and escalation.
- `app/agents/context.py`: builds task-scoped context and injects only results from declared dependencies.
- `app/providers/specialist_runtime.py`: provider protocol for specialist execution and QA.
- `app/providers/mock_specialist_runtime.py`: deterministic mock specialist output and configurable QA verdict sequences.
- `app/models/workflow.py`: structured QA verdict/review models and bounded provider retry/timeout settings.
- `app/orchestration/state.py`: active task cursor, revision count, current result/review, and LLM-call count.

### Communication

- `app/communication/message_models.py`: canonical typed message model and message enum.
- `app/communication/coordination.py`: two-round per-issue clarification/disagreement limit.
- `app/communication/coordinator.py`: linked INFORMATION_REQUEST / INFORMATION_RESPONSE exchange and DISAGREEMENT creation.

### Graph and CLI

- `app/orchestration/graph.py`: planning-only Phase 1 boundary remains available; default graph now routes through specialists, QA, revision, next-task advancement, and escalation.
- `app/orchestration/nodes.py`: planning call accounting and dispatch cursor initialization.
- `scripts/run_enterprise.py`: default CLI executes the complete local mock workflow; `--plan-only` retains the G1 planning-only demonstration.
- `backend/README.md`: updated setup, workflow scope, runtime, and command instructions.

## 4. Runtime behavior

The default mock workflow is:

1. Project Manager builds a bounded task plan.
2. Plan validation rejects invalid dependencies and orders tasks.
3. Dispatcher creates task assignments.
4. Assigned specialist acknowledges the task and produces a validated structured result.
5. QA/Compliance Officer reviews the result against that task's acceptance criteria.
6. APPROVED results are stored and made available only to downstream declared dependencies.
7. REJECTED results generate actionable REVIEW_FEEDBACK and route back to the same specialist.
8. Three autonomous revisions are permitted. A further rejection escalates.
9. ESCALATED verdicts, invalid provider results, timeout exhaustion, and call-budget exhaustion terminate safely with operational messages/events.
10. The workflow reaches COMPLETED only after every task has an approved result.

## 5. G2 acceptance evidence

| G2 criterion | Evidence | Local result |
|---|---|---|
| Multi-task objective is decomposed, assigned, and executed by at least two specialists | Default CLI runs three dependent tasks assigned to Research Analyst, Legal Counsel, and Technical Writer | Pass |
| Specialists produce validated structured outputs | `AgentTaskResult` validation and end-to-end graph assertions | Pass |
| Communication follows frozen message types | Canonical enum; execution messages; linked clarification request/response; disagreement coordinator and round-limit tests | Pass |
| QA approves or rejects with actionable feedback | Mock QA APPROVED/REJECTED/ESCALATED paths; rejected review requires revision instructions | Pass |
| Autonomous revision limit is enforced in code and tests | Three revision attempts recorded; fourth rejection escalates | Pass |
| Cycles, infinite loops, and unbounded debate are prevented | Topological DAG validation; bounded per-issue conversation ledger; max revision and provider budgets | Pass |
| Failure and escalation paths are demonstrated | Timeout/retry, invalid-output, QA-provider budget exhaustion, QA escalation tests | Pass |

## 6. Verification results

Executed locally on 2027-01-02 from `backend/` after the Member 2 ValueError disclosure finding was remediated:

- `ruff check app scripts tests` — passed (`All checks passed!`).
- `ruff format --check app scripts tests` — passed (`38 files already formatted`).
- `python -m pytest -q` — **85 passed** after the Member 2 ValueError disclosure regression coverage was added.
- `pip check` — `No broken requirements found.`
- Default CLI smoke test — exit code 0; three tasks executed and transitioned to `COMPLETED`, three QA approvals, zero revisions, 24 structured messages, 17 operational events; final status `COMPLETED`, `current_stage: WORKFLOW_COMPLETED`.
- Phase 1 regression CLI (`--plan-only`) — exit code 0; `workflow_status: RUNNING`, `current_stage: READY_FOR_EXECUTION`, `execution_scope: PLANNING_AND_ASSIGNMENT_ONLY`, `task_001: ASSIGNED`, `task_002`/`task_003: BACKLOG`.

## 7. Reproduction commands

From repository root:

```bash
cd backend
source .venv/bin/activate
ruff check app scripts tests
ruff format --check app scripts tests
python -m pytest -q
pip check

# Full local mock multi-agent execution and QA
python -m scripts.run_enterprise --objective "Prepare a comprehensive data privacy policy for a new technology startup."

# Phase 1 planning-only boundary
python -m scripts.run_enterprise --plan-only --objective "Prepare a comprehensive data privacy policy for a new technology startup."
```

## 8. Scope and limitations

- Specialist and QA outputs are deterministic mock content, not live model output.
- The mock provider does not use web search, document retrieval, or other external tools; its evidence lists remain empty.
- The default dependency chain produces two linked clarification request/response exchanges, each recorded as one round in graph state. The disagreement helper and dependent-task multi-revision path are also verified by automated tests (`test_agent_communication.py`, `test_runtime_integration.py`).
- Application-domain records are not persisted to PostgreSQL.
- No live FastAPI, SSE, FCM, or human approval/resume integration is included.
- The graph accepts an injected checkpointer (`InMemorySaver` verified across isolated threads) and runtime config, while production PostgreSQL checkpointer setup remains Member 2's work.
- Human-requested rework remains distinct from autonomous QA revision and is a later workflow concern.

## 9. Member 2 G2 review remediation summary

Member 2's `G2 review — Member 2 — Backend and Infrastructure` findings (A–G) were audited against `origin/feature/database-architecture`, `origin/feature/database-migrations`, `PHASE_0_CONTRACT_FREEZE.md`, and Master System Architecture v1.0:

| Finding | Remediation status | Details & artifact references |
|---|---|---|
| **A. Task lifecycle** | **Resolved in Member 1; DB alignment `DECISION REQUIRED`** | Added canonical 10-state `TaskStatus`, `VALID_TASK_TRANSITIONS`, `transition_task_status()`, and per-task state tracking across planning, execution, revision, and escalation. Documented lossy vs non-lossy differences against Member 2's SQL `pending`/`revision_requested`/`escalated`/`failed` and proposed additive SQL alignment in [P2_TASK_AND_EXECUTION_CONTRACT.md](../contracts/P2_TASK_AND_EXECUTION_CONTRACT.md). |
| **B. Workflow event envelope** | **Resolved internally; wire naming `DECISION REQUIRED`** | Replaced duplicate `_event()` helpers with shared `WorkflowEvent` + `build_workflow_event()` emitting UTC `"Z"` timestamps and JSON-serializable payloads. Documented sequence allocation ownership (Member 2 allocates project-level DB `sequence`), retry idempotency, and wire discrepancies (`id`/`event_id`, `type`/`event_type`) in [P2_WORKFLOW_EVENT_CONTRACT.md](../contracts/P2_WORKFLOW_EVENT_CONTRACT.md). |
| **C. Priority & message types** | **Messages resolved; Priority `DECISION REQUIRED`** | Verified all 12 canonical `AgentMessageType` members (`PROGRESS`, `ACKNOWLEDGEMENT`, `DISAGREEMENT`, etc.) with parametrized contract tests rejecting `PROGRESS_UPDATE` and `ACKNOWLEDGMENT`. Preserved `TaskPriority` (`CRITICAL`) without guessing until `G0-04` (`CRITICAL` vs `URGENT` vs `normal`) is confirmed by team agreement. |
| **D. Execution identity & lifecycle** | **Resolved in Member 1; slug-to-UUID `DECISION REQUIRED`** | Added `build_backend_initial_state()` (requiring backend-issued `organization_id`, `project_id`, `execution_id`, `thread_id`), pairwise-distinct UUID checks, entry-node `validate_runtime_identities()` (validating `RunnableConfig.configurable.thread_id`), and `READY_FOR_EXECUTION` stage separation. Documented semantic slug vs SQL UUID mapping proposal in [P2_TASK_AND_EXECUTION_CONTRACT.md](../contracts/P2_TASK_AND_EXECUTION_CONTRACT.md). |
| **E. Runtime integration boundary** | **Resolved & tested** | Updated `create_enterprise_graph()` to use fail-closed `AIRuntimeSettings` defaults and support independent `qa_provider` injection alongside `provider` and `specialist_provider`. Verified direct graph invocation and `InMemorySaver` cross-thread checkpoint isolation in `tests/test_runtime_integration.py` and documented adapter usage in [MEMBER_2_GRAPH_ADAPTER.md](../integration/MEMBER_2_GRAPH_ADAPTER.md). |
| **F. State serialization & validation** | **Resolved & documented** | Verified strict Pydantic `extra="forbid"`, UUID/UTC `"Z"` JSON round-tripping, and documented state-based `PlannedTask.dependencies` context filtering (pre-join-table) plus all 4 scenario JSON payloads in [P2_SERIALIZATION_EXAMPLES.md](../integration/P2_SERIALIZATION_EXAMPLES.md). |
| **G. Failure & budget behavior** | **Resolved & tested (including bug fixes)** | Added bounded retry/timeout/budget enforcement to `project_manager_node`, fixed a multi-revision `DebateRoundLimitError` crash on dependent tasks (`revision_number > 0`), added `ErrorContext` secret scrubbing (`events.py`), and added tests for invalid QA outputs, planning failures, provider retry isolation from QA revisions, and sanitized errors. |

### Remaining items requiring team agreement (`DECISION REQUIRED — TEAM AGREEMENT`)

1. **Task lifecycle alignment (`G0-07`):** Confirm whether Member 2 adopts canonical 10-state `TaskStatus` (`BACKLOG..CANCELLED`, additive SQL constraint) or defines an agreed lossy projection from Member 2's 8-state `tasks.status` (`pending`, `revision_requested`, `escalated`, `failed`).
2. **Task priority enum (`G0-04`):** Confirm `CRITICAL` vs `URGENT`, `MEDIUM` vs `normal`, and wire casing (`UPPER` vs `lower`).
3. **Workflow event wire envelope (`G0-06`):** Confirm `id` + `type` vs `event_id` + `event_type`, presence of `execution_id`/`schema_version` on SSE wire, and granular QA/task event names (`qa.review_completed` vs `qa.review_approved`/`qa.approved`).
4. **Task & agent semantic slug vs SQL UUID mapping (`G0-02`):** Confirm `task_key` / `agent_key` correlation columns in Member 2's persistence adapter.

## 9.1 Independent Member 2 review (2027-01-02)

Member 2 reviewed PR #2 at pinned head `67aed306de11f75342ff7d227c9b14b3b21f6418`. The standalone report `G2-Member-2-PR2.md` was supplied separately in the review exchange and is not a repository artifact. Member 2 independently ran the mock branch checks twice: **83 tests passed on each run**, with Ruff lint/format and `pip check` passing. The review scope did not include a combined FastAPI dependency test, live provider, PostgreSQL saver, or production write.

**Member 2 assessment:** the graph factory/provider injection, state/identity boundary and P2 in-memory checkpoint seam are accepted as feasible. FastAPI can invoke `graph.ainvoke` or `graph.astream` using backend-supplied trusted context and the supplied thread ID; routing, QA, retries and revisions remain inside Member 1's graph. Member 2's runtime adapter feasibility verdict is **PASS**. Overall G2 remains open.

**Finding remediated by Member 1:** `sanitize_exception_summary()` previously included arbitrary `ValueError` text. It now uses allowlisted operation labels and fixed public summaries; arbitrary exception/provider text is not interpolated. Regression coverage raises a synthetic `ValueError` from a specialist provider and checks that the marker does not appear in `error_context`, agent messages or workflow events. The new local suite result is **85 passed**.

**Replay clarification:** event-ID uniqueness deduplicates repeated delivery of the same envelope, not the re-execution of an uncheckpointed node that emits a new ID. The event contract now records this limit and assigns durable production replay identity/ordering to Member 2's persistence/checkpoint boundary.

**Member 2 proposals for cross-member confirmation:** adopt the 10-state task lifecycle; priorities `LOW`, `MEDIUM`, `HIGH`, `URGENT`; external event envelope `id` + `type` with the listed context/sequence/schema fields; and semantic task/agent keys internally mapped to database UUIDs through `task_key` and `agent_key`. These are recorded as proposals only until Members 1, 3 and 4 confirm the client-facing contract.

## 10. G2 review and sign-off

- [x] At least two specialist nodes with distinct role prompts and task-scoped context.
- [x] Structured specialist result and QA review contracts.
- [x] Canonical 12 message types and bounded clarification/disagreement helper.
- [x] QA verdicts and actionable rejection feedback.
- [x] Three-revision enforcement and escalation.
- [x] Provider timeout/retry/call-budget, planning failure, and sanitized error handling.
- [x] Direct graph invocation, separate QA provider injection, and `InMemorySaver` checkpoint isolation tests.
- [x] End-to-end local mock demonstration and 85 automated tests after the ValueError disclosure regression tests were added.
- [x] Member 2 independently passed the P2 runtime integration feasibility boundary at PR head `67aed30`; the arbitrary-`ValueError` disclosure finding has been remediated with regression coverage. Final G2 acceptance remains pending Member 2 confirmation of the follow-up commit and contract decisions.
- [ ] Members 3 and 4 review and confirm the task, assignment, message, priority, event and identity data shapes for their consumers.
- [ ] Team agreement recorded for the proposed 10-state lifecycle, priority enum, external event envelope and semantic-key/UUID mapping; explicit G2 gate Pass issued.

**Current decision: P2 is In Review.** Local remediation and all 85 local automated tests pass. Cross-member G2 review, `DECISION REQUIRED` team alignments, and explicit G2 sign-off remain open. Do not advance to P3 until G2 is explicitly passed.
