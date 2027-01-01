from pydantic import BaseModel, ConfigDict, Field, field_validator


class AgentDefinition(BaseModel):
    """Validated, capability-scoped definition of an AI employee."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    agent_id: str = Field(pattern=r"^[a-z][a-z0-9_]{2,63}$")
    name: str = Field(min_length=2, max_length=80)
    role: str = Field(min_length=2, max_length=80)
    department: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=12, max_length=500)
    capabilities: list[str] = Field(min_length=1, max_length=20)
    system_prompt: str = Field(min_length=20, max_length=6000)
    allowed_tools: list[str] = Field(default_factory=list, max_length=20)
    output_schema: str = Field(min_length=2, max_length=120)
    active: bool = True

    @field_validator("capabilities", "allowed_tools")
    @classmethod
    def values_must_be_unique(cls, values: list[str]) -> list[str]:
        normalized = [value.strip().lower() for value in values]
        if any(not value for value in normalized):
            raise ValueError("Values must not be empty")
        if len(normalized) != len(set(normalized)):
            raise ValueError("Values must be unique")
        return normalized
