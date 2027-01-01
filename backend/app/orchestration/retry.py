import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from app.orchestration.events import sanitize_exception_summary


class ProviderInvocationError(RuntimeError):
    """Raised when a bounded provider call exhausts retries or call budget."""

    def __init__(
        self,
        message: str,
        *,
        attempts: int,
        budget_exhausted: bool = False,
    ) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.budget_exhausted = budget_exhausted


async def invoke_with_retry(
    operation: Callable[[], Awaitable[Any]],
    *,
    operation_name: str,
    retries: int,
    timeout_seconds: float,
    calls_used: int,
    max_calls: int,
) -> tuple[Any, int]:
    """Execute a provider operation within timeout, retry, and total-call limits."""

    attempts = 0
    last_error: Exception | None = None

    for _ in range(retries + 1):
        if calls_used + attempts >= max_calls:
            raise ProviderInvocationError(
                "The configured LLM call budget has been exhausted.",
                attempts=attempts,
                budget_exhausted=True,
            )
        attempts += 1
        try:
            return await asyncio.wait_for(operation(), timeout=timeout_seconds), attempts
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            last_error = exc

    summary = (
        sanitize_exception_summary(last_error, operation=operation_name)
        if last_error is not None
        else f"{operation_name} failed without a response."
    )
    raise ProviderInvocationError(
        f"{operation_name} failed after {attempts} bounded attempt(s): {summary}",
        attempts=attempts,
        budget_exhausted=False,
    ) from last_error
