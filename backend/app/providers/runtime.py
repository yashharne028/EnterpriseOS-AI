import os
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from app.providers.base import PlanningProvider
from app.providers.mock import MockLLMProvider
from app.providers.mock_specialist_runtime import MockSpecialistRuntimeProvider
from app.providers.specialist_runtime import QAReviewProvider, SpecialistRuntimeProvider


class AIProviderMode(StrEnum):
    """Provider modes explicitly supported by the current AI foundation milestone."""

    MOCK = "mock"


@dataclass(frozen=True)
class AIRuntimeSettings:
    """Minimal, secret-free configuration for the Phase 1/2 local runtime."""

    provider_mode: AIProviderMode = AIProviderMode.MOCK

    @classmethod
    def from_environment(
        cls,
        environ: Mapping[str, str] | None = None,
    ) -> "AIRuntimeSettings":
        source = os.environ if environ is None else environ
        configured_mode = source.get("ENTERPRISEOS_AI_PROVIDER", "mock").strip().lower()

        try:
            mode = AIProviderMode(configured_mode)
        except ValueError as exc:
            supported = ", ".join(item.value for item in AIProviderMode)
            raise ValueError(
                f"Unsupported ENTERPRISEOS_AI_PROVIDER '{configured_mode}'. "
                f"Phase 1 supports: {supported}."
            ) from exc

        return cls(provider_mode=mode)


def create_planning_provider(
    settings: AIRuntimeSettings | None = None,
) -> PlanningProvider:
    """Build the configured planning provider, failing closed if unsupported."""

    runtime_settings = settings or AIRuntimeSettings.from_environment()

    if runtime_settings.provider_mode is AIProviderMode.MOCK:
        return MockLLMProvider()

    raise ValueError(f"Provider mode '{runtime_settings.provider_mode}' is not implemented.")


def create_specialist_runtime_provider(
    settings: AIRuntimeSettings | None = None,
) -> SpecialistRuntimeProvider:
    """Build the configured specialist runtime provider, failing closed if unsupported."""

    runtime_settings = settings or AIRuntimeSettings.from_environment()

    if runtime_settings.provider_mode is AIProviderMode.MOCK:
        return MockSpecialistRuntimeProvider()

    raise ValueError(f"Provider mode '{runtime_settings.provider_mode}' is not implemented.")


def create_qa_review_provider(
    settings: AIRuntimeSettings | None = None,
) -> QAReviewProvider:
    """Build the configured independent QA review provider."""

    return create_specialist_runtime_provider(settings)
