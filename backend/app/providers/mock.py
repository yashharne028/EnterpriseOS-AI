from app.models.workflow import (
    PlannedTask,
    PlanningRequest,
    ProjectPlan,
    TaskPriority,
)


class MockLLMProvider:
    """Deterministic, credential-free provider for tests and the first CLI demo."""

    async def generate_plan(self, request: PlanningRequest) -> ProjectPlan:
        objective = request.objective.strip()
        privacy_related = any(
            phrase in objective.lower()
            for phrase in ("privacy", "personal data", "data protection", "gdpr", "consent")
        )

        if privacy_related:
            tasks = [
                PlannedTask(
                    task_id="task_001",
                    title="Research applicable privacy requirements",
                    description=(
                        "Identify relevant privacy and data protection requirements for the "
                        "organization and record supporting source references."
                    ),
                    required_capabilities=["web_research", "source_summarization"],
                    dependencies=[],
                    priority=TaskPriority.HIGH,
                    acceptance_criteria=[
                        "Relevant requirements and jurisdiction assumptions are identified",
                        "Supporting source references are recorded",
                    ],
                    expected_deliverables=["Privacy requirements research brief"],
                ),
                PlannedTask(
                    task_id="task_002",
                    title="Analyze data practices and compliance obligations",
                    description=(
                        "Translate the research into practical obligations, data handling "
                        "controls and unresolved compliance questions."
                    ),
                    required_capabilities=["legal_analysis", "regulatory_compliance"],
                    dependencies=["task_001"],
                    priority=TaskPriority.HIGH,
                    acceptance_criteria=[
                        "Key obligations are mapped to the stated business context",
                        "Assumptions and unresolved legal questions are explicit",
                    ],
                    expected_deliverables=["Compliance analysis and control checklist"],
                ),
                PlannedTask(
                    task_id="task_003",
                    title="Draft the executive-ready privacy policy",
                    description=(
                        "Prepare a structured privacy policy using the approved research and "
                        "compliance analysis, preserving caveats and outstanding questions."
                    ),
                    required_capabilities=["technical_writing", "document_structuring"],
                    dependencies=["task_002"],
                    priority=TaskPriority.HIGH,
                    acceptance_criteria=[
                        "The draft covers the agreed policy sections",
                        "The document identifies assumptions and items requiring legal review",
                    ],
                    expected_deliverables=["Draft data privacy policy"],
                ),
            ]
            summary = (
                "Research, assess and prepare a data privacy policy with traceable assumptions."
            )
        else:
            tasks = [
                PlannedTask(
                    task_id="task_001",
                    title="Extract objective requirements and context",
                    description=(
                        "Identify the outcome, scope, constraints, stakeholders and information "
                        "needed to complete the assigned business objective."
                    ),
                    required_capabilities=["information_extraction", "source_summarization"],
                    dependencies=[],
                    priority=TaskPriority.HIGH,
                    acceptance_criteria=[
                        "The objective is translated into explicit requirements",
                        "Missing information and assumptions are documented",
                    ],
                    expected_deliverables=["Requirements and context brief"],
                ),
                PlannedTask(
                    task_id="task_002",
                    title="Analyze options and recommend an approach",
                    description=(
                        "Evaluate feasible approaches against the requirements and constraints "
                        "and produce a reasoned recommendation."
                    ),
                    required_capabilities=["business_analysis", "strategic_planning"],
                    dependencies=["task_001"],
                    priority=TaskPriority.HIGH,
                    acceptance_criteria=[
                        "At least one feasible approach is evaluated",
                        "Risks, assumptions and trade-offs are documented",
                    ],
                    expected_deliverables=["Options analysis and recommendation"],
                ),
                PlannedTask(
                    task_id="task_003",
                    title="Prepare the structured executive deliverable",
                    description=(
                        "Synthesize the approved analysis into a clear deliverable that responds "
                        "to the original objective and its acceptance criteria."
                    ),
                    required_capabilities=["technical_writing", "document_structuring"],
                    dependencies=["task_002"],
                    priority=TaskPriority.MEDIUM,
                    acceptance_criteria=[
                        "The deliverable addresses the original objective",
                        "Open questions and follow-up actions are visible",
                    ],
                    expected_deliverables=["Executive-ready deliverable draft"],
                ),
            ]
            summary = (
                "Extract requirements, evaluate an approach and prepare an executive deliverable."
            )

        return ProjectPlan(
            objective=objective,
            project_summary=summary,
            execution_strategy=(
                "Use a bounded sequential plan. Complete prerequisite analysis before dependent "
                "work, then prepare a structured deliverable for independent quality review."
            ),
            tasks=tasks,
            expected_deliverables=[item for task in tasks for item in task.expected_deliverables],
        )
