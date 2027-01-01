from collections import defaultdict
from collections.abc import Sequence

from app.models.agent import AgentDefinition
from app.models.workflow import AgentTaskResult, PlannedTask, QAReview, QAVerdict
from app.providers.specialist_runtime import SpecialistRuntimeProvider


class MockSpecialistRuntimeProvider(SpecialistRuntimeProvider):
    """Deterministic local specialist/QA provider; makes no external calls."""

    def __init__(
        self,
        *,
        review_verdicts: dict[str, Sequence[QAVerdict | str]] | None = None,
    ) -> None:
        self._review_verdicts = {
            task_id: [QAVerdict(verdict) for verdict in verdicts]
            for task_id, verdicts in (review_verdicts or {}).items()
        }
        self._review_counts: dict[str, int] = defaultdict(int)

    async def execute_task(
        self,
        *,
        agent: AgentDefinition,
        task: PlannedTask,
        context: dict,
    ) -> AgentTaskResult:
        objective = str(context.get("objective", ""))
        dependency_results = context.get("dependency_results", [])
        revision_number = int(context.get("revision_number", 0))

        dependency_note = (
            f"Dependency inputs received: {len(dependency_results)} approved result(s)."
        )
        revision_note = (
            f"Revision pass {revision_number}: applied the latest QA feedback."
            if revision_number
            else "Initial task execution."
        )
        summary = (
            f"{agent.name} completed the bounded task: {task.title}. "
            "This is deterministic mock output, not externally researched evidence."
        )
        content = (
            "[LOCAL MOCK RESULT]\n"
            f"Agent: {agent.name} ({agent.agent_id})\n"
            f"Task: {task.title}\n"
            f"Objective: {objective}\n"
            f"Task description: {task.description}\n"
            f"{dependency_note}\n"
            f"{revision_note}\n"
            "Result: A structured draft addressing the task description and acceptance criteria.\n"
            "Limitations: No web search, document retrieval, external system, or live LLM was used."
        )
        return AgentTaskResult(
            task_id=task.task_id,
            agent_id=agent.agent_id,
            status="COMPLETED",
            summary=summary,
            content=content,
            evidence=[],
            completion_notes=[
                "Mock provider output; evidence collection is not simulated.",
                "Output is limited to the task and approved dependency context.",
            ],
            unresolved_issues=[],
        )

    async def review_task(
        self,
        *,
        reviewer: AgentDefinition,
        task: PlannedTask,
        result: AgentTaskResult,
        review_criteria: list[str],
    ) -> QAReview:
        sequence = self._review_verdicts.get(task.task_id, [QAVerdict.APPROVED])
        review_index = self._review_counts[task.task_id]
        self._review_counts[task.task_id] += 1
        verdict = sequence[min(review_index, len(sequence) - 1)]

        if verdict is QAVerdict.APPROVED:
            return QAReview(
                task_id=task.task_id,
                reviewer_agent_id=reviewer.agent_id,
                verdict=verdict,
                summary=f"Mock QA approved the structured result for '{task.title}'.",
                findings=[
                    f"Result is present and associated with task '{task.task_id}'.",
                    f"{len(review_criteria)} acceptance criteria were supplied for review.",
                ],
                revision_instructions=[],
            )

        if verdict is QAVerdict.REJECTED:
            return QAReview(
                task_id=task.task_id,
                reviewer_agent_id=reviewer.agent_id,
                verdict=verdict,
                summary=f"Mock QA requests a bounded revision for '{task.title}'.",
                findings=["The configured mock scenario requests an additional level of detail."],
                revision_instructions=[
                    "Clarify how the result addresses each acceptance criterion.",
                    "Make assumptions and limitations more explicit.",
                ],
            )

        return QAReview(
            task_id=task.task_id,
            reviewer_agent_id=reviewer.agent_id,
            verdict=QAVerdict.ESCALATED,
            summary=f"Mock QA escalated '{task.title}' for human or policy review.",
            findings=["The configured mock scenario requires escalation."],
            revision_instructions=[],
        )
