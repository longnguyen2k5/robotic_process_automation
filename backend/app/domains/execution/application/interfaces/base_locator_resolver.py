from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from backend.app.domains.compiler.domain.schemas.steps.locator import (
    LocatorStrategy,
)

T = TypeVar("T")


class BaseLocatorResolver(ABC, Generic[T]):
    @abstractmethod
    def resolve(self, locator_strategy: LocatorStrategy) -> T:
        pass
