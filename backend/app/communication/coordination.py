class DebateRoundLimitError(ValueError):
    """Raised when an issue exceeds its configured clarification/debate budget."""


class BoundedConversationLedger:
    """Tracks clarification/debate rounds per issue outside model-generated text."""

    def __init__(self, rounds_by_issue: dict[str, int] | None = None) -> None:
        self._rounds_by_issue = rounds_by_issue if rounds_by_issue is not None else {}

    def record_round(self, issue_id: str, *, max_rounds: int = 2) -> int:
        if not issue_id.strip():
            raise ValueError("issue_id must not be empty")
        if not 0 <= max_rounds <= 2:
            raise ValueError("max_rounds must be between 0 and 2")

        current = self._rounds_by_issue.get(issue_id, 0)
        if current >= max_rounds:
            raise DebateRoundLimitError(
                f"Issue '{issue_id}' reached its maximum of {max_rounds} debate rounds"
            )

        next_round = current + 1
        self._rounds_by_issue[issue_id] = next_round
        return next_round

    def rounds_used(self, issue_id: str) -> int:
        return self._rounds_by_issue.get(issue_id, 0)
