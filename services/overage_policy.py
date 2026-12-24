from abc import ABC, abstractmethod
from dataclasses import dataclass

from exceptions import AppError
from models.ai_plan import OveragePolicy


@dataclass(frozen=True)
class OverageContext:
    name: str
    limit: int
    approved_top_up: int
    used_after: int


class IOveragePolicy(ABC):
    @abstractmethod
    def check(self, context: OverageContext) -> str | None:
        """Called only when usage would exceed the limit.

        Raise AppError to block, return a warning message to allow the usage
        with an alert, or return None to allow it quietly.
        """


class HardCapPolicy(IOveragePolicy):
    def check(self, context: OverageContext) -> str | None:
        raise AppError(f"Token budget exhausted for {context.name}.")


class SoftCapPolicy(IOveragePolicy):
    def check(self, context: OverageContext) -> str | None:
        return (
            f"{context.name} is over its token budget "
            f"({context.used_after}/{context.limit})"
        )


class TopUpRequiredPolicy(IOveragePolicy):
    def check(self, context: OverageContext) -> str | None:
        if context.used_after > context.limit + context.approved_top_up:
            raise AppError(
                f"Token budget exhausted for {context.name}. "
                "Raise a token increase request."
            )
        return None


DEFAULT_POLICIES: dict[OveragePolicy, IOveragePolicy] = {
    OveragePolicy.HARD_CAP: HardCapPolicy(),
    OveragePolicy.SOFT_CAP: SoftCapPolicy(),
    OveragePolicy.TOP_UP_REQUIRED: TopUpRequiredPolicy(),
}
