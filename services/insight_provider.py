from abc import ABC, abstractmethod

from models.insights import Insight, InsightData, InsightQuestion


class IInsightProvider(ABC):
    @abstractmethod
    def insights(self, data: InsightData) -> list[Insight]:
        """Return recommendations for the given snapshot."""

    @abstractmethod
    def risk_summary(self, data: InsightData) -> str:
        """Return a plain-English summary of the current risks."""

    @abstractmethod
    def answer(self, question: InsightQuestion, data: InsightData) -> str:
        """Answer one of the supported questions."""
