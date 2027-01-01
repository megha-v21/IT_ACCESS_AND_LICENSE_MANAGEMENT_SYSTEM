from abc import ABC, abstractmethod

from exceptions import AppError
from models.claim import Claim


class IClaimRepository(ABC):
    @abstractmethod
    def add(self, claim: Claim) -> None: ...

    @abstractmethod
    def get(self, claim_id: str) -> Claim | None: ...

    @abstractmethod
    def update(self, claim: Claim) -> None: ...

    @abstractmethod
    def list_all(self) -> list[Claim]: ...

    def next_id(self) -> str:
        """C2001, C2002, ... built from the claims already stored."""
        numbers = [int(c.claim_id[1:]) for c in self.list_all()]
        return f"C{max(numbers, default=2000) + 1}"


class InMemoryClaimRepository(IClaimRepository):
    def __init__(self) -> None:
        self._claims: dict[str, Claim] = {}

    def add(self, claim: Claim) -> None:
        if claim.claim_id in self._claims:
            raise AppError(f"Claim {claim.claim_id} already exists.")
        self._claims[claim.claim_id] = claim

    def get(self, claim_id: str) -> Claim | None:
        return self._claims.get(claim_id)

    def update(self, claim: Claim) -> None:
        if claim.claim_id not in self._claims:
            raise AppError(f"Claim {claim.claim_id} does not exist.")
        self._claims[claim.claim_id] = claim

    def list_all(self) -> list[Claim]:
        return list(self._claims.values())
