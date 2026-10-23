from backend.app.domains.execution.infrastructure.windows_desktop.desktop_executor import (
    DesktopExecutor,
)
from backend.app.domains.execution.infrastructure.windows_desktop.desktop_locator_resolver import (
    DesktopLocatorResolver,
    ResolvedDesktopElement,
)
from backend.app.domains.execution.infrastructure.windows_desktop.os_probes import (
    OSProbes,
)

__all__ = [
    "DesktopExecutor",
    "DesktopLocatorResolver",
    "ResolvedDesktopElement",
    "OSProbes",
]
