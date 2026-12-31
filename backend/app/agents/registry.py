from collections.abc import Iterable

from app.models.agent import AgentDefinition


class AgentRegistryError(ValueError):
    """Raised when an agent registration or capability match is invalid."""


class AgentRegistry:
    """In-memory registry of approved agent definitions and capabilities."""

    def __init__(self, agents: Iterable[AgentDefinition] = ()) -> None:
        self._agents: dict[str, AgentDefinition] = {}
        for agent in agents:
            self.register(agent)

    def register(self, agent: AgentDefinition) -> None:
        if agent.agent_id in self._agents:
            raise AgentRegistryError(f"Agent '{agent.agent_id}' is already registered")
        self._agents[agent.agent_id] = agent

    def get(self, agent_id: str) -> AgentDefinition:
        try:
            agent = self._agents[agent_id]
        except KeyError as exc:
            raise AgentRegistryError(f"Unknown agent '{agent_id}'") from exc
        if not agent.active:
            raise AgentRegistryError(f"Agent '{agent_id}' is inactive")
        return agent

    def list_active(self) -> list[AgentDefinition]:
        return sorted(
            (agent for agent in self._agents.values() if agent.active),
            key=lambda agent: agent.agent_id,
        )

    def match_capabilities(self, required: Iterable[str]) -> AgentDefinition:
        required_set = {item.strip().lower() for item in required if item.strip()}
        if not required_set:
            raise AgentRegistryError("At least one required capability is needed")

        candidates = [
            agent
            for agent in self._agents.values()
            if agent.active and required_set.issubset(set(agent.capabilities))
        ]
        if not candidates:
            missing = ", ".join(sorted(required_set))
            raise AgentRegistryError(f"No active registered agent supports: {missing}")

        return sorted(candidates, key=lambda agent: (len(agent.capabilities), agent.agent_id))[0]


def build_default_registry() -> AgentRegistry:
    """Create the approved Sprint 1 specialist set and independent QA role."""

    return AgentRegistry(
        [
            AgentDefinition(
                agent_id="research_analyst",
                name="Research Analyst",
                role="Domain Expert",
                department="Research",
                description="Finds and summarizes relevant information and supporting evidence.",
                capabilities=["web_research", "information_extraction", "source_summarization"],
                system_prompt=(
                    "You are a careful research analyst. Use only approved sources and tools. "
                    "Separate verified evidence from assumptions and cite source references."
                ),
                allowed_tools=["web_search", "document_retrieval"],
                output_schema="AgentTaskResult",
            ),
            AgentDefinition(
                agent_id="legal_counsel",
                name="Legal Counsel",
                role="Domain Expert",
                department="Legal & Compliance",
                description="Analyzes legal requirements and drafts policy-oriented guidance.",
                capabilities=["legal_analysis", "policy_drafting", "regulatory_compliance"],
                system_prompt=(
                    "You are a cautious legal domain expert. Identify jurisdictional assumptions, "
                    "cite supplied authority, flag uncertainty and never invent legal sources."
                ),
                allowed_tools=["document_retrieval", "policy_library_search"],
                output_schema="AgentTaskResult",
            ),
            AgentDefinition(
                agent_id="technical_writer",
                name="Technical Writer",
                role="Domain Expert",
                department="Communication",
                description="Creates clear, structured and professional business documents.",
                capabilities=["technical_writing", "document_structuring", "business_writing"],
                system_prompt=(
                    "You are a professional technical writer. Preserve source meaning, satisfy "
                    "acceptance criteria and clearly label assumptions and unresolved questions."
                ),
                allowed_tools=["document_retrieval"],
                output_schema="AgentTaskResult",
            ),
            AgentDefinition(
                agent_id="business_analyst",
                name="Business Analyst",
                role="Domain Expert",
                department="Operations",
                description="Analyzes requirements, options, implications and business strategy.",
                capabilities=["business_analysis", "requirements_analysis", "strategic_planning"],
                system_prompt=(
                    "You are a structured business analyst. Make assumptions explicit, compare "
                    "options against constraints and provide actionable recommendations."
                ),
                allowed_tools=["document_retrieval"],
                output_schema="AgentTaskResult",
            ),
            AgentDefinition(
                agent_id="qa_compliance_officer",
                name="QA & Compliance Officer",
                role="Quality",
                department="Quality",
                description=(
                    "Independently evaluates deliverables against requirements and evidence."
                ),
                capabilities=["quality_review", "evidence_assessment", "constraint_validation"],
                system_prompt=(
                    "You are an independent QA and compliance reviewer. Evaluate submitted work "
                    "against explicit criteria and return structured findings, "
                    "not hidden reasoning."
                ),
                allowed_tools=["document_retrieval"],
                output_schema="QAReview",
            ),
        ]
    )
