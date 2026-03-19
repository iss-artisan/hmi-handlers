"""Agent client interface."""
from abc import ABC, abstractmethod

from src.domain.schemas.registration import HandlerRegistration


class IAgentClient(ABC):
    """Agent client interface for handler registration."""

    @abstractmethod
    async def register_handler(self, registration: HandlerRegistration) -> bool:
        """Register handler with Agent.

        Args:
            registration: Handler registration data

        Returns:
            True if registration successful
        """
        pass
