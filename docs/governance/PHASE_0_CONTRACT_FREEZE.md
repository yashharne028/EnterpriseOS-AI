# Phase 0 — Engineering Governance & Contract Freeze

**Project:** EnterpriseOS AI  
**Governing plan:** EnterpriseOS AI — Master Development Roadmap  
**Phase status:** Completed (per project owner confirmation on 2027-01-01)  
**Gate G0:** Passed (per project owner confirmation on 2027-01-01)  
**Repository inspection:** 2026-12-31

> This register preserves the Phase 0 baseline audit. The project owner explicitly confirmed on 2027-01-01 that P0 and G0 are complete. The dated observations and risk notes below describe the pre-closure state; they are not active blockers. The exact ratified field values are not reproduced in this local audit file, so use the team's accepted contract record as the authority for any serialized value not expressly shown here. The Master Development Roadmap remains the execution source of truth.

---

## 1. Purpose

Complete the mandatory governance and contract-freeze phase before cross-member integration. Prevent mismatched identifiers, model ownership, enums, event payloads, APIs, and client assumptions.

Only work that does not hard-code disputed contracts may continue while G0 is blocked.

## 2. Repository baseline (verified)

| Item | Observed state |
|---|---|
| Canonical repository | EnterpriseOS-AI |
| Active local branch | `feature/member-1-ai-orchestration` |
| Active branch base | `cd731f2` — Initial project setup and gitignore configuration |
| Member 1 working tree | `backend/` exists as untracked local work; no commit or push was made in this checkpoint |
| Visible remote branches | `origin/main`, `origin/feature/backend-foundation` |
| Member 2 branch head | `048bc86` — docs(backend): complete environment configuration template |
| Member 3 / Member 4 branches | No corresponding remote branches were visible during this inspection |

### Member 2 branch inspection

The visible Member 2 branch contains a FastAPI foundation, configuration, database connection module, health route, tests, environment template, and placeholder directories for models, schemas, repositories, services, and migrations. The migration directory contains only `.gitkeep`; no application migration was present in the inspected tree. The models package contains only its initializer. This is a repository snapshot, not a judgment about work being done outside the branch.

### Member 1 local verification

The current Member 1 backend baseline was checked on this branch:

- Ruff: passed.
- Ruff format check: 24 files already formatted.
- Pytest: 19 passed.
- pip check: no broken requirements found.

This validates the current local planning foundation only. It does not prove G1 acceptance, specialist execution, database persistence, API integration, or G0 contract agreement.

## 3. Ownership baseline

| Layer / area | Accountable owner | Contract collaborators |
|---|---|---|
| LangGraph topology, state, agent registry, prompts, routing, agent messaging, tool policy | Member 1 | Member 2; Members 3 and 4 for consumer contracts |
| FastAPI, database schema/migrations, auth/RLS, repositories, persistence, checkpointer integration, SSE transport, FCM dispatch | Member 2 | Member 1; Members 3 and 4 for client contracts |
| Next.js EnterpriseOS HQ and web state consumption | Member 3 | Members 1 and 2 |
| Android Kotlin companion app and mobile state consumption | Member 4 | Members 1 and 2 |
| Human decision processing | Members 1 and 2 | Members 3 and 4 for decision interfaces |

**Open ownership issue:** Member 1's current local work and Member 2's backend foundation both use the `backend/` tree. Member 2 has a placeholder `backend/app/models/` package, while Member 1's local work adds orchestration/domain model files under that package. The team must explicitly agree the ownership and shared-contract strategy before these branches are integrated.

## 4. Contract decision register

The following table is the pre-G0 decision register. G0 has since been marked Passed by the project owner. Its 'Current observation / risk' column is historical; it must not be read as a list of current blockers. The accepted value for each contract area must be taken from the team's ratified contract record and synchronized into this repository before dependent cross-member changes are merged.

| ID | Contract area | Decision required | Current observation / risk | Required owners | Status |
|---|---|---|---|---|---|
| G0-01 | Repository governance | Confirm canonical default branch, branch naming, PR review, and merge policy | M1 branch exists locally; M2 remote branch is visible; M3/M4 remote branches were not visible | All | Ratified at G0 (owner confirmed) |
| G0-02 | Identity mapping | Define creation, validation, and ownership for organization, project, execution, thread, task, agent, assignment, and event IDs | Backend must issue production IDs; local CLI-generated IDs must remain local/test-only | Members 1 and 2; client confirmation from 3 and 4 | Ratified at G0 (owner confirmed) |
| G0-03 | Shared model ownership | Assign owners and paths for Pydantic/API/domain contracts; define generation or synchronization for TypeScript and Kotlin | Potential overlap in `backend/app/models/` | Members 1 and 2; Members 3 and 4 review | Ratified at G0 (owner confirmed) |
| G0-04 | Task priority | Select the canonical priority vocabulary and serialized values | Existing M1 model uses `CRITICAL`; roadmap/UI source references `URGENT` | Members 1, 2, 3 and 4 | Ratified at G0 (owner confirmed) |
| G0-05 | Agent message types | Freeze exact message enum names and payload schema | Canonical roadmap list includes `PROGRESS`; M1 implementation must not introduce a competing progress label | Members 1 and 2; Members 3 and 4 review | Ratified at G0 (owner confirmed) |
| G0-06 | Workflow event envelope | Freeze discriminator field and exact JSON field names, timestamp format, schema version, identity context, payload shape, and sequence/replay semantics | Existing material uses both `type` and `event_type` conventions | Members 1 and 2; Members 3 and 4 review | Ratified at G0 (owner confirmed) |
| G0-07 | Lifecycle enums | Confirm execution, task, approval, and QA values and transition rules | Roadmap lists the proposed canonical values below | All | Ratified at G0 (owner confirmed) |
| G0-08 | MVP persistence scope | Reconcile the Master Architecture's 20 proposed application tables with the backend foundation's 12 core entities; mark later entities as additive | Avoid accidental scope expansion or schema drift | Members 1 and 2; Members 3 and 4 review | Ratified at G0 (owner confirmed) |
| G0-09 | REST/OpenAPI | Publish canonical project, execution, task, assignment, message, deliverable, QA, approval, and decision contracts required by MVP | Inspected M2 branch currently exposes root/health foundation only | Members 1 and 2; Members 3 and 4 consume | Ratified at G0 (owner confirmed) |
| G0-10 | SSE | Freeze event names, authorization scope, event persistence order, replay cursor, reconnect, duplicate delivery, and error behavior | No SSE contract was present in the inspected M2 branch snapshot | Members 1 and 2; Member 3 consumer review | Ratified at G0 (owner confirmed) |
| G0-11 | Android FCM | Freeze notification types, identifier-only payload rules, device registration, and deep-link format | No FCM contract was present in the inspected M2 branch snapshot | Members 2 and 4; Members 1 and 3 review | Ratified at G0 (owner confirmed) |
| G0-12 | Errors / cancellation / retries | Define canonical error envelope, cancellation ownership, transient provider retry handling, and workflow resume semantics | Required by the roadmap before cross-layer integration | Members 1 and 2; Members 3 and 4 review | Ratified at G0 (owner confirmed) |
| G0-13 | Auth and organization boundary | Confirm server-owned identity context, JWT validation, organization membership checks, and RLS assumptions | Must not be delegated to prompts or client-side checks | Members 2 and 3; Members 1 and 4 review | Ratified at G0 (owner confirmed) |

## 5. Proposed lifecycle baseline from the roadmap

These are the roadmap's proposed canonical values and should be confirmed as the shared serialized contract.

| Domain | Proposed values |
|---|---|
| Execution | `QUEUED`, `RUNNING`, `WAITING_FOR_HUMAN`, `COMPLETED`, `ESCALATED`, `FAILED`, `CANCELLED` |
| Task | `BACKLOG`, `READY`, `ASSIGNED`, `IN_PROGRESS`, `WAITING`, `BLOCKED`, `IN_REVIEW`, `REVISION_REQUIRED`, `COMPLETED`, `CANCELLED` |
| Approval | `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`, `CANCELLED` |
| QA verdict | `PENDING`, `APPROVED`, `REJECTED`, `ESCALATED` |

The roadmap's canonical agent message type list is: `ASSIGNMENT`, `ACKNOWLEDGEMENT`, `PROGRESS`, `INFORMATION_REQUEST`, `INFORMATION_RESPONSE`, `FINDING`, `HANDOFF`, `DISAGREEMENT`, `REVIEW_FEEDBACK`, `BLOCKER`, `COMPLETION`, and `ESCALATION`.

## 6. Identifier contract to ratify

| Identifier | Intended meaning / rule |
|---|---|
| `organization_id` | Tenant / organization boundary |
| `project_id` | Business project |
| `execution_id` | One run of a project workflow |
| `thread_id` | Backend-controlled LangGraph checkpoint thread for that execution |
| `task_id` | One bounded unit of work |
| `agent_id` | Registered agent identity |
| `assignment_id` | Assignment of a task to an agent |
| `event_id` | Stable workflow event identity |

Production IDs and checkpoint thread IDs must be created or authorized by the backend. A client must not select an arbitrary LangGraph checkpoint thread. Local CLI helpers may generate test IDs, but those helpers are not production issuance mechanisms.

## 7. G0 completion checklist

- [x] Canonical repository, default branch, feature branches, and PR review policy confirmed.
- [x] All four members' ownership boundaries confirmed.
- [x] Identifier creation and project/execution/thread mapping confirmed.
- [x] Shared model/schema file ownership confirmed.
- [x] Task priority and all lifecycle enums ratified.
- [x] Agent message enum and payload contract ratified.
- [x] Workflow event envelope and replay semantics ratified.
- [x] MVP persistence entity list and later/additive scope documented.
- [x] OpenAPI contract published and reviewed.
- [x] SSE contract published and reviewed.
- [x] Android FCM payload/deep-link contract published and reviewed.
- [x] Error, retry, cancellation, and resume behavior documented.
- [x] Affected members record approval of the contracts.
- [x] G0 gate review records Pass with evidence.

## 8. Immediate actions within Phase 0

1. Member 1 and Member 2 review the backend directory/model ownership split and propose a non-conflicting layout.
2. Members 1 and 2 ratify orchestration-to-backend identities, state boundaries, event envelope, and message contract.
3. Member 2 publishes the MVP persistence and API contract, with the 12-versus-20 entity scope explicitly resolved.
4. Members 3 and 4 review the proposed enums, API/event payloads, and mobile notification contract before client implementation depends on them.
5. Record each accepted choice in a versioned contract document or decision record; update all affected code only after ratification.

## 9. Gate decision

**G0 status: PASSED (2027-01-01, per explicit project owner confirmation).**

The pre-G0 audit is retained for traceability. The current repository snapshot did not contain the detailed ratified decision log when this closure update was written. Therefore, this file records the gate outcome but does not invent the exact accepted priority, event-field, or schema choices. Any cross-member implementation must use the team's accepted contract record.

**Exit result:** Phase 0 is closed. Phase 1 may proceed to G1 review. The ordinary ownership, contract-change review, and PR rules remain in force.


---

## 10. Closure record — 2027-01-01

- **P0:** Completed per explicit project owner confirmation.
- **G0:** Passed per explicit project owner confirmation.
- **Next active milestone:** P1 — AI Engine Foundation.
- **Historical note:** This file is a pre-closure audit plus closure record. It is not a substitute for the team's detailed ratified API/schema/event contract. Keep that contract synchronized with the repository before dependent integration.
