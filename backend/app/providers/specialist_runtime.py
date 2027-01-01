from typing import Any, Protocol

from app.models.agent import AgentDefinition
from app.models.workflow import AgentTaskResult, PlannedTask, QAReview


class SpecialistExecutionProvider(Protocol):
    """Provider contract for bounded specialist task execution."""

    async def execute_task(
        self,
        *,
        agent: AgentDefinition,
        task: PlannedTask,
        context: dict[str, Any],
    ) -> AgentTaskResult:
        """Execute one task with only its authorized task-scoped context."""
        ...


class QAReviewProvider(Protocol):
    """Provider contract for independent QA and compliance review."""

    async def review_task(
        self,
        *,
        reviewer: AgentDefinition,
        task: PlannedTask,
        result: AgentTaskResult,
        review_criteria: list[str],
    ) -> QAReview:
        """Return a structured QA decision and actionable revision feedback."""
        ...


class SpecialistRuntimeProvider(SpecialistExecutionProvider, QAReviewProvider, Protocol):
    """Combined runtime contract implemented by unified local mock providers."""
