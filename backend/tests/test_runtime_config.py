import asyncio
import json

import pytest

from app.providers.mock import MockLLMProvider
from app.providers.runtime import AIProviderMode, AIRuntimeSettings, create_planning_provider
from scripts.run_enterprise import run


def test_runtime_defaults_to_mock_without_credentials() -> None:
    settings = AIRuntimeSettings.from_environment({})

    assert settings.provider_mode is AIProviderMode.MOCK
    assert isinstance(create_planning_provider(settings), MockLLMProvider)


def test_runtime_reads_explicit_mock_provider_setting() -> None:
    settings = AIRuntimeSettings.from_environment({"ENTERPRISEOS_AI_PROVIDER": " MOCK "})

    assert settings.provider_mode is AIProviderMode.MOCK


def test_runtime_rejects_unimplemented_provider_mode() -> None:
    with pytest.raises(ValueError, match="Phase 1 supports: mock"):
        AIRuntimeSettings.from_environment({"ENTERPRISEOS_AI_PROVIDER": "openai"})


def test_cli_output_identifies_local_mock_and_scope(monkeypatch, capsys) -> None:
    monkeypatch.setenv("ENTERPRISEOS_AI_PROVIDER", "mock")

    asyncio.run(
        run(
            "Prepare a comprehensive data privacy policy for a new technology startup.",
            plan_only=True,
        )
    )
    report = json.loads(capsys.readouterr().out)

    assert report["runtime_mode"] == "LOCAL_MOCK"
    assert report["provider"] == "mock"
    assert report["execution_scope"] == "PLANNING_AND_ASSIGNMENT_ONLY"
    assert "No live LLM" in report["notice"]
    assert report["current_stage"] == "READY_FOR_EXECUTION"
