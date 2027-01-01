from typing import Protocol

from app.models.workflow import PlanningRequest, ProjectPlan


class PlanningProvider(Protocol):
    """Provider contract consumed by the Project Manager node."""

    async def generate_plan(self, request: PlanningRequest) -> ProjectPlan:
        """Return a structured plan for the supplied objective."""
        ...
