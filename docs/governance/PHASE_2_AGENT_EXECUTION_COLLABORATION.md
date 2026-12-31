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

Executed locally on 2027-01-01 from `backend/`:

- `ruff check app scripts tests` — passed.
- `ruff format --check app scripts tests` — passed; 34 files already formatted.
- `python -m pytest -q` — **37 passed**.
- `pip check` — no broken requirements found.
- Default CLI smoke test — exit code 0; three tasks executed, three QA approvals, zero revisions, 24 structured messages, 17 operational events; final status `COMPLETED`.
- Phase 1 regression CLI (`--plan-only`) — ends at `READY_FOR_EXECUTION` with `PLANNING_AND_ASSIGNMENT_ONLY`.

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
- The default dependency chain produces two linked clarification request/response exchanges, each recorded as one round in graph state. The disagreement helper is also covered by a two-round limit test; the default scenario does not need a disagreement to complete.
- Application-domain records are not persisted to PostgreSQL.
- No live FastAPI, SSE, FCM, or human approval/resume integration is included.
- The graph accepts an injected checkpointer but production checkpointer setup remains Member 2's work.
- Human-requested rework remains distinct from autonomous QA revision and is a later workflow concern.

## 9. G2 review and sign-off

- [x] At least two specialist nodes with distinct role prompts and task-scoped context.
- [x] Structured specialist result and QA review contracts.
- [x] Canonical message types and bounded clarification/disagreement helper.
- [x] QA verdicts and actionable rejection feedback.
- [x] Three-revision enforcement and escalation.
- [x] Provider timeout/retry/call-budget and invalid-output handling.
- [x] End-to-end local mock demonstration and automated tests.
- [ ] Member 2 reviews the orchestration/runtime integration boundary for the next persistence/API milestone.
- [ ] Members 3 and 4 review the task, assignment, message, and event data shapes for their consumers.
- [ ] Affected-member G2 review and explicit gate Pass are recorded.

**Current decision: P2 is In Review.** The local mock workflow and all local G2 technical checks are passing. Cross-member consumer review and explicit G2 sign-off remain open. Do not advance to P3 until G2 is accepted and Member 2's persistence/API integration plan is ready.
