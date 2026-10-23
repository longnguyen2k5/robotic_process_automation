from __future__ import annotations

from functools import lru_cache

from backend.app.core import config
from backend.app.domains.compiler.application.blueprint_registry_service import (
    BlueprintRegistryService,
)
from backend.app.domains.compiler.application.compiler_service import RPACompiler
from backend.app.domains.compiler.application.form_inspector_service import (
    FormInspectorService,
)
from backend.app.domains.compiler.application.symbol_registry_service import (
    SymbolRegistryService,
)
from backend.app.domains.compiler.infrastructure.gitops_loader import (
    GitOpsLoader,
)
from backend.app.domains.compiler.infrastructure.symbol_reader import (
    GitOpsSymbolReader,
)


def get_gitops_loader() -> GitOpsLoader:
    """Dependency cung cấp GitOpsLoader để đọc và parse Blueprint/Action/Step."""
    return GitOpsLoader(gitops_repo_path=str(config.GITOPS_DIR))


def get_symbol_reader() -> GitOpsSymbolReader:
    """Dependency cung cấp GitOpsSymbolReader để đọc symbols từ file GitOps."""
    return GitOpsSymbolReader(repo_path=config.GITOPS_DIR)


@lru_cache()
def get_symbol_registry_service() -> SymbolRegistryService:
    """Singleton dependency cung cấp SymbolRegistryService với in-memory cache."""
    reader = get_symbol_reader()
    return SymbolRegistryService(symbol_reader=reader)


def get_blueprint_registry() -> BlueprintRegistryService:
    """Dependency cung cấp BlueprintRegistryService."""
    loader = get_gitops_loader()
    return BlueprintRegistryService(gitops_loader=loader)


def get_compiler_service() -> RPACompiler:
    """Dependency cung cấp RPACompiler cho JIT step compilation."""
    return RPACompiler()


def get_form_inspector_service() -> FormInspectorService:
    """Dependency cung cấp FormInspectorService để sinh Dynamic Form."""
    registry = get_blueprint_registry()
    return FormInspectorService(registry_service=registry)


__all__ = [
    "get_gitops_loader",
    "get_symbol_reader",
    "get_symbol_registry_service",
    "get_blueprint_registry",
    "get_compiler_service",
    "get_form_inspector_service",
]
