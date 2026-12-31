from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TaskPriority(StrEnum):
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


class PlannedTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(pattern=r"^[a-z][a-z0-9_]{2,63}$")
    title: str = Field(min_length=5, max_length=160)
    description: str = Field(min_length=12, max_length=2000)
    required_capabilities: list[str] = Field(min_length=1, max_length=10)
    assigned_agent_id: str | None = None
    dependencies: list[str] = Field(default_factory=list, max_length=12)
    priority: TaskPriority = TaskPriority.MEDIUM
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
    status: str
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
