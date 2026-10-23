from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from backend.app.domains.compiler.application.dtos.executable_step import (
    ExecutableStepDTO,
)
from backend.app.domains.execution.application.dtos.executor_result_dto import (
    ExecutorResultDTO,
)
from backend.app.domains.execution.application.interfaces.base_locator_resolver import (
    BaseLocatorResolver,
)

T = TypeVar("T")


class BaseExecutor(ABC, Generic[T]):
    """Worker thực thi vật lý (Stateless). Chỉ thuần túy thực thi và trả về DTO kết quả."""

    resolver: BaseLocatorResolver[T]

    @abstractmethod
    async def execute_step(
        self, executable_step: ExecutableStepDTO
    ) -> ExecutorResultDTO:
        """Thực hiện tương tác vật lý trực tiếp lên đối tượng của nền tảng."""
