from pydantic import BaseModel, ConfigDict, Field


class ToolDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tool_id: str = Field(pattern=r"^[a-z][a-z0-9_]{2,63}$")
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=10, max_length=500)
    input_schema: dict[str, object]
    output_schema: dict[str, object]
    mock_only: bool = True


class ToolRegistry:
    """Metadata-only tool registry; execution adapters are added in a later milestone."""

    def __init__(self, tools: list[ToolDefinition] | None = None) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: ToolDefinition) -> None:
        if tool.tool_id in self._tools:
            raise ValueError(f"Tool '{tool.tool_id}' is already registered")
        self._tools[tool.tool_id] = tool

    def get(self, tool_id: str) -> ToolDefinition:
        try:
            return self._tools[tool_id]
        except KeyError as exc:
            raise ValueError(f"Unknown tool '{tool_id}'") from exc

    def validate_agent_tools(self, allowed_tools: list[str]) -> list[ToolDefinition]:
        return [self.get(tool_id) for tool_id in allowed_tools]


def build_mock_tool_registry() -> ToolRegistry:
    return ToolRegistry(
        [
            ToolDefinition(
                tool_id="web_search",
                name="Web Search",
                description="Search approved public sources using a validated query.",
                input_schema={
                    "type": "object",
                    "properties": {"query": {"type": "string", "maxLength": 500}},
                    "required": ["query"],
                    "additionalProperties": False,
                },
                output_schema={"type": "object", "properties": {"sources": {"type": "array"}}},
            ),
            ToolDefinition(
                tool_id="document_retrieval",
                name="Document Retrieval",
                description="Retrieve documents visible within the authorized project context.",
                input_schema={
                    "type": "object",
                    "properties": {"query": {"type": "string", "maxLength": 500}},
                    "required": ["query"],
                    "additionalProperties": False,
                },
                output_schema={"type": "object", "properties": {"references": {"type": "array"}}},
            ),
            ToolDefinition(
                tool_id="policy_library_search",
                name="Policy Library Search",
                description="Search an approved policy library for relevant source material.",
                input_schema={
                    "type": "object",
                    "properties": {"topic": {"type": "string", "maxLength": 250}},
                    "required": ["topic"],
                    "additionalProperties": False,
                },
                output_schema={"type": "object", "properties": {"matches": {"type": "array"}}},
            ),
        ]
    )
