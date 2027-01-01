from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TaskPriority(StrEnum):
    # Pending team confirmation at G0-04 compatibility review:
    # Brief v1.1 uses URGENT; Member 2 SQL/OpenAPI uses lowercase low/normal/high/urgent.
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ExecutionStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    WAITING_FOR_HUMAN = "WAITING_FOR_HUMAN"
    COMPLETED = "COMPLETED"
    ESCALATED = "ESCALATED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskStatus(StrEnum):
    BACKLOG = "BACKLOG"
    READY = "READY"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING = "WAITING"
    BLOCKED = "BLOCKED"
    IN_REVIEW = "IN_REVIEW"
    REVISION_REQUIRED = "REVISION_REQUIRED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


VALID_TASK_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.BACKLOG: frozenset({TaskStatus.READY, TaskStatus.BLOCKED, TaskStatus.CANCELLED}),
    TaskStatus.READY: frozenset({TaskStatus.ASSIGNED, TaskStatus.BLOCKED, TaskStatus.CANCELLED}),
    TaskStatus.ASSIGNED: frozenset(
        {TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, TaskStatus.CANCELLED}
    ),
    TaskStatus.IN_PROGRESS: frozenset(
        {TaskStatus.WAITING, TaskStatus.BLOCKED, TaskStatus.IN_REVIEW, TaskStatus.CANCELLED}
    ),
    TaskStatus.WAITING: frozenset(
        {TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, TaskStatus.CANCELLED}
    ),
    TaskStatus.BLOCKED: frozenset(
        {TaskStatus.READY, TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED}
    ),
    TaskStatus.IN_REVIEW: frozenset(
        {
            TaskStatus.COMPLETED,
            TaskStatus.REVISION_REQUIRED,
            TaskStatus.BLOCKED,
            TaskStatus.CANCELLED,
        }
    ),
    TaskStatus.REVISION_REQUIRED: frozenset(
        {TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, TaskStatus.CANCELLED}
    ),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}


def transition_task_status(current: TaskStatus, target: TaskStatus) -> TaskStatus:
    """Validate and apply an explicit task lifecycle transition."""

    if current is target:
        return target
    allowed = VALID_TASK_TRANSITIONS[current]
    if target not in allowed:
        raise ValueError(f"Invalid task status transition: '{current.value}' -> '{target.value}'")
    return target


class PlannedTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(pattern=r"^[a-z][a-z0-9_]{2,63}$")
    title: str = Field(min_length=5, max_length=160)
    description: str = Field(min_length=12, max_length=2000)
    required_capabilities: list[str] = Field(min_length=1, max_length=10)
    assigned_agent_id: str | None = None
    dependencies: list[str] = Field(default_factory=list, max_length=12)
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.BACKLOG
    acceptance_criteria: list[str] = Field(min_length=1, max_length=12)
    expected_deliverables: list[str] = Field(min_length=1, max_length=8)

    @field_validator("required_capabilities", "dependencies")
    @classmethod
    def list_values_must_be_unique(cls, values: list[str]) -> list[str]:
        normalized = [value.strip().lower() for value in values]
        if any(not value for value in normalized):
            raise ValueError("List values must not be empty")
        if len(normalized) != len(set(normalized)):
            raise ValueError("List values must be unique")
        return normalized


class ProjectPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objective: str = Field(min_length=12, max_length=2000)
    project_summary: str = Field(min_length=12, max_length=1000)
    execution_strategy: str = Field(min_length=12, max_length=2000)
    tasks: list[PlannedTask] = Field(min_length=1, max_length=12)
    expected_deliverables: list[str] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def task_ids_must_be_unique(self) -> "ProjectPlan":
        ids = [task.task_id for task in self.tasks]
        if len(ids) != len(set(ids)):
            raise ValueError("Task IDs must be unique")
        return self


class PlanningRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    objective: str = Field(min_length=12, max_length=2000)
    constraints: list[str] = Field(default_factory=list, max_length=30)
    context_references: list[str] = Field(default_factory=list, max_length=30)
    available_agent_ids: list[str] = Field(min_length=1, max_length=30)


class AgentAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assignment_id: UUID
    task_id: str
    agent_id: str
    assigned_by: str = "project_manager"
    assignment_status: str = "ASSIGNED"


class AgentTaskResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str
    agent_id: str
    status: TaskStatus = TaskStatus.COMPLETED
    summary: str = Field(min_length=1, max_length=1000)
    content: str = Field(min_length=1, max_length=20_000)
    evidence: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    completion_notes: list[str] = Field(default_factory=list, max_length=20)
    unresolved_issues: list[str] = Field(default_factory=list, max_length=20)


class ExecutionBudget(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_tasks: int = Field(default=12, ge=1, le=50)
    max_llm_calls: int = Field(default=20, ge=1, le=100)
    max_tool_calls: int = Field(default=20, ge=0, le=100)
    max_revisions_per_task: int = Field(default=3, ge=0, le=3)
    max_debate_rounds_per_issue: int = Field(default=2, ge=0, le=2)
    max_provider_retries: int = Field(default=2, ge=0, le=3)
    provider_timeout_seconds: float = Field(default=60.0, gt=0, le=120)
    max_total_tokens: int = Field(default=8000, ge=256, le=100_000)


class QAVerdict(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"


class QAReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str
    reviewer_agent_id: str = "qa_compliance_officer"
    verdict: QAVerdict
    summary: str = Field(min_length=8, max_length=1000)
    findings: list[str] = Field(default_factory=list, max_length=20)
    revision_instructions: list[str] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def rejected_review_requires_actionable_feedback(self) -> "QAReview":
        if self.verdict is QAVerdict.REJECTED and not self.revision_instructions:
            raise ValueError("Rejected QA reviews must include revision instructions")
        return self


class ErrorContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,79}$")
    summary: str = Field(min_length=1, max_length=300)
    category: str = Field(default="ORCHESTRATION", pattern=r"^[A-Z][A-Z0-9_]{1,39}$")
    retryable: bool = False


class WorkflowEvent(BaseModel):
    """Execution-level event envelope emitted by the AI orchestration graph.

    Note: `sequence` is execution-local within standalone graph state. Member 2's
    persistence layer owns authoritative project-scoped sequence allocation.
    """

    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    sequence: int = Field(ge=1)
    organization_id: UUID
    project_id: UUID
    execution_id: UUID
    task_id: str | None = None
    agent_id: str | None = None
    type: str = Field(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    schema_version: int = Field(default=1, ge=1)
    payload: dict[str, Any] = Field(default_factory=dict)
