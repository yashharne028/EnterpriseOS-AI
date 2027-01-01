# P2 Serialization & Validation Examples

All JSON excerpts below were captured directly from `create_enterprise_graph()` execution using deterministic local mock providers (`tests/test_runtime_integration.py` / verified run output).

## Verified Serialization Properties

- **UUIDs:** Serialized as canonical lowercase RFC 4122 strings (`organization_id`, `project_id`, `execution_id`, `thread_id`, `assignment_id`, `message_id`, `event_id`).
- **Timestamps:** `AgentMessage.timestamp` and `WorkflowEvent.occurred_at` serialize as UTC ISO-8601 strings with `Z` suffix (`YYYY-MM-DDTHH:MM:SS.ffffffZ`).
- **Enums:** `TaskStatus`, `TaskPriority`, `ExecutionStatus`, `QAVerdict`, and `AgentMessageType` are `StrEnum` subclasses serialized as strings.
- **Nullable vs. Optional:** `AgentMessage.task_id`, `AgentMessage.recipient_agent_id`, `AgentMessage.related_message_id`, `WorkflowEvent.task_id`, `WorkflowEvent.agent_id`, `EnterpriseState["error_context"]`, `EnterpriseState["human_decision"]`, `EnterpriseState["human_feedback"]` are explicit `null` when absent.
- **Strict Pydantic Models:** `PlannedTask`, `ProjectPlan`, `AgentAssignment`, `AgentTaskResult`, `QAReview`, `ExecutionBudget`, `ErrorContext`, `WorkflowEvent`, and `AgentMessage` all set `extra="forbid"`.

---

## Scenario 1: Successful Execution (`COMPLETED`)

```json
{
  "organization_id": "11111111-1111-4111-8111-111111111111",
  "project_id": "22222222-2222-4222-8222-222222222222",
  "execution_id": "33333333-3333-4333-8333-333333333301",
  "thread_id": "44444444-4444-4444-8444-444444444401",
  "workflow_status": "COMPLETED",
  "current_stage": "WORKFLOW_COMPLETED",
  "llm_calls_used": 7,
  "current_task_id": "task_003",
  "current_task_revision_count": 0,
  "tasks": [
    {
      "task_id": "task_001",
      "status": "COMPLETED",
      "priority": "HIGH",
      "assigned_agent_id": "research_analyst",
      "dependencies": []
    },
    {
      "task_id": "task_002",
      "status": "COMPLETED",
      "priority": "HIGH",
      "assigned_agent_id": "legal_counsel",
      "dependencies": ["task_001"]
    },
    {
      "task_id": "task_003",
      "status": "COMPLETED",
      "priority": "HIGH",
      "assigned_agent_id": "technical_writer",
      "dependencies": ["task_002"]
    }
  ],
  "agent_assignments": [
    {
      "assignment_id": "d36fdb77-2c05-4484-9a8d-ad7ab1c365bb",
      "task_id": "task_001",
      "agent_id": "research_analyst",
      "assigned_by": "project_manager",
      "assignment_status": "ASSIGNED"
    }
  ],
  "task_results_sample": [
    {
      "task_id": "task_001",
      "agent_id": "research_analyst",
      "status": "COMPLETED",
      "summary": "Research Analyst completed the bounded task: Research applicable privacy requirements. This is deterministic mock output, not externally researched evidence.",
      "content": "[LOCAL MOCK RESULT]\nAgent: Research Analyst (research_analyst)\nTask: Research applicable privacy requirements\nObjective: Prepare a comprehensive data privacy policy for a new technology startup.\nTask description: Identify relevant privacy and data protection requirements for the organization and record supporting source references.\nDependency inputs received: 0 approved result(s).\nInitial task execution.\nResult: A structured draft addressing the task description and acceptance criteria.\nLimitations: No web search, document retrieval, external system, or live LLM was used.",
      "evidence": [],
      "completion_notes": [
        "Mock provider output; evidence collection is not simulated.",
        "Output is limited to the task and approved dependency context."
      ],
      "unresolved_issues": []
    }
  ],
  "qa_results_sample": {
    "task_id": "task_003",
    "reviewer_agent_id": "qa_compliance_officer",
    "verdict": "APPROVED",
    "summary": "Mock QA approved the structured result for 'Draft the executive-ready privacy policy'.",
    "findings": [
      "Result is present and associated with task 'task_003'.",
      "2 acceptance criteria were supplied for review."
    ],
    "revision_instructions": []
  },
  "revision_history": [],
  "execution_budget": {
    "max_tasks": 12,
    "max_llm_calls": 20,
    "max_tool_calls": 20,
    "max_revisions_per_task": 3,
    "max_debate_rounds_per_issue": 2,
    "max_provider_retries": 2,
    "provider_timeout_seconds": 60.0,
    "max_total_tokens": 8000
  },
  "error_context": null
}
```

---

## Scenario 2: QA Rejection -> Revision -> Approval (`COMPLETED`, 1 Revision)

```json
{
  "execution_id": "33333333-3333-4333-8333-333333333302",
  "workflow_status": "COMPLETED",
  "current_stage": "WORKFLOW_COMPLETED",
  "llm_calls_used": 9,
  "qa_results": [
    {
      "task_id": "task_001",
      "reviewer_agent_id": "qa_compliance_officer",
      "verdict": "REJECTED",
      "summary": "Mock QA requests a bounded revision for 'Research applicable privacy requirements'.",
      "findings": [
        "The configured mock scenario requests an additional level of detail."
      ],
      "revision_instructions": [
        "Clarify how the result addresses each acceptance criterion.",
        "Make assumptions and limitations more explicit."
      ]
    },
    {
      "task_id": "task_001",
      "reviewer_agent_id": "qa_compliance_officer",
      "verdict": "APPROVED",
      "summary": "Mock QA approved the structured result for 'Research applicable privacy requirements'.",
      "findings": [
        "Result is present and associated with task 'task_001'.",
        "2 acceptance criteria were supplied for review."
      ],
      "revision_instructions": []
    }
  ],
  "revision_history": [
    {
      "task_id": "task_001",
      "revision_number": 1,
      "revision_source": "AUTONOMOUS_QA",
      "instructions": [
        "Clarify how the result addresses each acceptance criterion.",
        "Make assumptions and limitations more explicit."
      ],
      "review_summary": "Mock QA requests a bounded revision for 'Research applicable privacy requirements'."
    }
  ],
  "error_context": null
}
```

---

## Scenario 3: Escalation After Autonomous Revision Limit (`ESCALATED`, 3 Revisions / 4th Rejection)

```json
{
  "execution_id": "33333333-3333-4333-8333-333333333303",
  "workflow_status": "ESCALATED",
  "current_stage": "EXECUTION_ESCALATED",
  "llm_calls_used": 9,
  "current_task_id": "task_001",
  "current_task_revision_count": 3,
  "tasks": [
    {
      "task_id": "task_001",
      "status": "BLOCKED",
      "priority": "HIGH",
      "assigned_agent_id": "research_analyst",
      "dependencies": []
    },
    {
      "task_id": "task_002",
      "status": "BACKLOG",
      "priority": "HIGH",
      "assigned_agent_id": "legal_counsel",
      "dependencies": ["task_001"]
    },
    {
      "task_id": "task_003",
      "status": "BACKLOG",
      "priority": "HIGH",
      "assigned_agent_id": "technical_writer",
      "dependencies": ["task_002"]
    }
  ],
  "revision_history": [
    {
      "task_id": "task_001",
      "revision_number": 1,
      "revision_source": "AUTONOMOUS_QA",
      "instructions": [
        "Clarify how the result addresses each acceptance criterion.",
        "Make assumptions and limitations more explicit."
      ],
      "review_summary": "Mock QA requests a bounded revision for 'Research applicable privacy requirements'."
    },
    {
      "task_id": "task_001",
      "revision_number": 2,
      "revision_source": "AUTONOMOUS_QA",
      "instructions": [
        "Clarify how the result addresses each acceptance criterion.",
        "Make assumptions and limitations more explicit."
      ],
      "review_summary": "Mock QA requests a bounded revision for 'Research applicable privacy requirements'."
    },
    {
      "task_id": "task_001",
      "revision_number": 3,
      "revision_source": "AUTONOMOUS_QA",
      "instructions": [
        "Clarify how the result addresses each acceptance criterion.",
        "Make assumptions and limitations more explicit."
      ],
      "review_summary": "Mock QA requests a bounded revision for 'Research applicable privacy requirements'."
    }
  ],
  "error_context": {
    "code": "QA_ESCALATION",
    "summary": "Mock QA requests a bounded revision for 'Research applicable privacy requirements'.",
    "category": "QA",
    "retryable": false
  }
}
```

---

## Scenario 4: Provider Failure & Exhausted Retries (`ESCALATED`)

```json
{
  "execution_id": "33333333-3333-4333-8333-333333333304",
  "workflow_status": "ESCALATED",
  "current_stage": "EXECUTION_ESCALATED",
  "current_task_id": "task_001",
  "tasks": [
    {
      "task_id": "task_001",
      "status": "BLOCKED",
      "priority": "HIGH",
      "assigned_agent_id": "research_analyst",
      "dependencies": []
    },
    {
      "task_id": "task_002",
      "status": "BACKLOG",
      "priority": "HIGH",
      "assigned_agent_id": "legal_counsel",
      "dependencies": ["task_001"]
    },
    {
      "task_id": "task_003",
      "status": "BACKLOG",
      "priority": "HIGH",
      "assigned_agent_id": "technical_writer",
      "dependencies": ["task_002"]
    }
  ],
  "messages_sample": [
    {
      "message_id": "6d97093b-0c09-49b2-96a2-28ca200f1ea0",
      "organization_id": "11111111-1111-4111-8111-111111111111",
      "project_id": "22222222-2222-4222-8222-222222222222",
      "execution_id": "33333333-3333-4333-8333-333333333304",
      "task_id": "task_001",
      "sender_agent_id": "research_analyst",
      "recipient_agent_id": "project_manager",
      "message_type": "ESCALATION",
      "content": "Execution was escalated after the configured retry/budget policy.",
      "related_message_id": null,
      "timestamp": "2027-01-01T18:28:26.246550Z"
    }
  ],
  "workflow_events_tail": [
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
    }
  ],
  "error_context": {
    "code": "SPECIALIST_PROVIDER_FAILED",
    "summary": "Specialist execution (research_analyst) failed after 3 bounded attempt(s): Specialist execution (research_analyst) timed out before receiving a valid response.",
    "category": "PROVIDER",
    "retryable": true
  }
}
```
