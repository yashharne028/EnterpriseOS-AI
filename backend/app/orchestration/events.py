import re
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from app.models.workflow import ErrorContext, WorkflowEvent
from app.orchestration.state import EnterpriseState

_SECRET_PATTERN = re.compile(
    r"(?i)(bearer\s+[a-z0-9._\-]+|sk-[a-z0-9\-_]{6,}|aiza[0-9a-z\-_]{8,}|"
    r"ghp_[a-z0-9]{8,}|github_pat_[a-z0-9_]{8,})"
)


def scrub_sensitive_text(text: str, *, max_length: int = 240) -> str:
    """Remove credential-like patterns and normalize length for operational summaries."""

    single_line = " ".join(text.split())
    scrubbed = _SECRET_PATTERN.sub("[REDACTED]", single_line)
    if len(scrubbed) > max_length:
        return f"{scrubbed[: max_length - 3].rstrip()}..."
    return scrubbed or "Unspecified operational error."


def sanitize_exception_summary(exc: Exception, *, operation: str) -> str:
    """Build a bounded, secret-free error summary from an exception."""

    if isinstance(exc, TimeoutError):
        return f"{operation} timed out before receiving a valid response."
    if isinstance(exc, ValidationError):
        return (
            f"{operation} returned output that failed schema validation "
            f"({len(exc.errors())} error(s))."
        )
    if isinstance(exc, ValueError):
        return scrub_sensitive_text(f"{operation} failed validation: {exc}")
    return f"{operation} failed due to an unexpected {type(exc).__name__}."


def build_error_context(
    *,
    code: str,
    summary: str,
    category: str = "ORCHESTRATION",
    retryable: bool = False,
) -> dict[str, Any]:
    """Create a validated, sanitized error context dictionary."""

    model = ErrorContext(
        code=code,
        summary=scrub_sensitive_text(summary, max_length=300),
        category=category,
        retryable=retryable,
    )
    return model.model_dump(mode="json")


def build_workflow_event(
    state: EnterpriseState,
    event_type: str,
    *,
    task_id: str | None = None,
    agent_id: str | None = None,
    payload: dict[str, Any] | None = None,
    sequence: int | None = None,
) -> dict[str, Any]:
    """Build and serialize one validated workflow event envelope."""

    event = WorkflowEvent(
        sequence=sequence if sequence is not None else len(state.get("workflow_events", [])) + 1,
        organization_id=UUID(state["organization_id"]),
        project_id=UUID(state["project_id"]),
        execution_id=UUID(state["execution_id"]),
        task_id=task_id,
        agent_id=agent_id,
        type=event_type,
        payload=payload or {},
    )
    return event.model_dump(mode="json")
