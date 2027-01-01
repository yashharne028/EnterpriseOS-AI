# EnterpriseOS AI · Day 2
**Backend design for team review** | Sprint 1 | Member 2

The existing app exposes GET / and GET /api/v1/health. All business routes below are proposals. The companion OpenAPI file covers the initial project, task and workforce endpoints for client mocks. No database changes are included.

## 1. First migration

```mermaid
erDiagram
    AUTH_USERS ||--o| PROFILES : identifies
    PROFILES ||--o{ ORGANIZATION_MEMBERS : joins
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : includes
    ORGANIZATIONS ||--o{ PROJECTS : owns
    ORGANIZATIONS ||--o{ AGENTS : employs
    PROJECTS ||--o{ TASKS : contains
    AGENTS o|--o{ TASKS : handles
```

Every application table has a UUID primary key named id. Use timestamptz for times, UTC on the wire. Add created_at and updated_at for mutable resources. Index foreign keys. A question mark indicates a nullable value.

| Table | Fields and constraints |
|---|---|
| profiles | id references auth.users.id, full_name text, avatar_url text? |
| organizations | name text, slug text unique, created_by → profiles |
| organization_members | organization_id → organizations, user_id → profiles, role (owner, member, viewer), joined_at. Unique organization_id + user_id |
| projects | organization_id, created_by → profiles, title, description, constraints JSONB array of strings, status, execution_id UUID unique. Index organization_id + created_at + id |
| agents | organization_id, name, role, department, description, capabilities and allowed_tools text arrays, model_config JSONB (server only), status. Unique organization_id + id |
| tasks | organization_id, project_id, title, description, status, priority, assigned_agent_id?, acceptance_criteria text array, revision_count integer default 0. Index project_id + status and assigned_agent_id |

Use composite foreign keys (organization_id, project_id) and (organization_id, assigned_agent_id) against matching unique pairs. This stops a task from referencing another organization's agent. Add task_dependencies(project_id, task_id, depends_on_id) as a supporting join table when scheduling begins. Both tasks must belong to that project. Reject self-links, duplicate edges and cycles before scheduling.

## 2. History and review

```mermaid
erDiagram
    TASKS ||--o{ AGENT_ASSIGNMENTS : records
    AGENTS ||--o{ AGENT_ASSIGNMENTS : receives
    PROJECTS ||--o{ AGENT_MESSAGES : contains
    TASKS ||--o{ DELIVERABLES : produces
    DELIVERABLES ||--o{ QA_REVIEWS : receives
    DELIVERABLES ||--o{ APPROVAL_DECISIONS : receives
    PROJECTS ||--o{ WORKFLOW_EVENTS : emits
```

Carry organization_id and project_id through child tables. Enforce matching parents with composite keys. Preserve historical rows when a member leaves.

| Remaining core table | Required detail |
|---|---|
| agent_assignments | task_id, agent_id, assigned_by (manager agent), assignment_status, assigned_at, completed_at?. One active assignment per task. Update the task pointer in the same transaction |
| agent_messages | task_id?, sender_agent_id, recipient_agent_id, message_type, content, metadata_json, related_message_id?, created_at |
| deliverables | task_id, agent_id, artifact_key, version_number, artifact_type, title, content or storage_path, created_at. Unique task + artifact_key + version. Append revisions |
| qa_reviews | task_id, deliverable_id, reviewer_agent_id, verdict (APPROVED, REJECTED, ESCALATED), findings, revision_instructions, revision_number, created_at |
| approval_decisions | approval_request_id unique, deliverable_id, reviewer_id → profiles, decision, feedback_notes, decision_source, created_at |
| workflow_events | task_id?, agent_id?, execution_id, sequence, event_type, payload_json, occurred_at. Unique project + sequence for ordered replay |

Supporting tables beyond the 12 core entities are proposed separately. Add approval_requests in Week 4 to represent pending work before any decision exists. Bind each request to a specific version, execution and interrupt. Add device_tokens in Week 5. Keep LangGraph checkpoints in its own managed schema.

## 3. Team contracts

**Member 1 · AI** — Accept project_id, execution_id, objective from projects.description, and constraints as a list of strings. Initialize empty collections in EnterpriseState. Member 2 persists project and execution identifiers before dispatch, supplies a stable thread_id per execution and calls create_enterprise_graph(checkpointer=checkpointer, config=runtime_config). Member 1 owns routing. Resume the same thread after a decision. A new run gets a new execution and thread. After three automatic revisions on a task, escalate unresolved work. Human feedback preserves the count.

**Member 3 · Web** — Submit the following body to POST /api/v1/projects with the active organization header and bearer token. On 201, display the persisted project, then load its tasks. Empty tasks are valid while planning. Project creation queues work once the graph adapter is available. Closing the tab must not cancel execution.

```json
{"title":"Gym launch","description":"Plan a gym launch in Akola.","constraints":["Budget up to INR 50000"]}
```

**Member 4 · Android** — Reuse project and task responses. Propose GET /approvals?status=pending and GET /approvals/{id} for the queue and detail. Include request ID, project, exact deliverable version, QA findings and history. POST /approvals/{id}/decision with Idempotency-Key and {"decision":"reject","feedback_notes":"Include a cost breakdown."}. Proposed choices are approve, reject, clarify and escalate. Require feedback unless approving. Lock the pending request, validate reviewer and version, persist once, then enqueue resume or escalation. Identical retries return the saved response. Conflicting or stale decisions return 409. Refresh the queue after success.

**Member 2 · Backend** — Verify Supabase bearer JWT signature via JWKS, issuer, audience and expiry. Derive actor from sub. X-Organization-ID selects a workspace, never grants access. Check current membership and enforce RLS under user context. Owner manages membership and approves, member creates projects, viewer reads. Bootstrap the organization and owner together. Test anonymous denial, forged workspace headers, cross-organization reads and writes, viewer writes, and removed memberships. Never return secrets or model_config.

## 4. Follow-up routes and events

All paths below use /api/v1. These are planned additions outside the initial OpenAPI subset.

| Area | Methods and paths |
|---|---|
| Management | GET /organizations/{id}, PATCH /projects/{id}, PATCH /tasks/{id}, POST /tasks/{id}/instructions |
| Messages | GET /projects/{id}/messages, GET /tasks/{id}/messages |
| Outputs | GET /projects/{id}/deliverables, GET /tasks/{id}/deliverables, GET /tasks/{id}/reviews |
| Events | GET /projects/{id}/events and GET /projects/{id}/stream |
| Mobile | GET /notifications, POST /devices/register plus the approval routes above |

SSE uses authenticated fetch, event_id as the SSE id, event_type as event name and a JSON envelope with event_id, event_type, organization_id, project_id, task_id, agent_id, occurred_at and payload. Task and agent IDs may be null. Persist before broadcast. Resolve Last-Event-ID to the project sequence, replay later events in order and deduplicate by event_id. If the cursor expired, refetch the project and tasks. Send heartbeat comments during idle periods.

## 5. Decisions before Day 3

- Member 1 confirms objective mapping, statuses and retry handling.
- Member 3 confirms workspace header, list pagination and event replay.
- Member 4 confirms approval choices and retry semantics.
- Member 2 records agreement on the owner-only approval rule and organization bootstrap. Draft incremental SQL under backend/supabase/migrations in dependency order. Enable RLS before exposing tables. Test in an isolated database before applying shared changes.

Source basis — Member 2 engineering specification §§5–11 and 17, Member 1 EnterpriseState, and the web and Android endpoint proposals. Role names, headers, status vocabulary, supporting tables and response shapes are proposed team decisions.
