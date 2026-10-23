from unittest.mock import MagicMock

import pytest
from backend.app.domains.compiler.application.blueprint_registry_service import (
    BlueprintRegistryService,
)
from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
    ParsedBlueprintDTO,
    SystemClassification,
)
from backend.app.domains.compiler.domain.schemas.blueprint import (
    BlueprintClassification,
    BlueprintOptions,
)
from backend.app.domains.compiler.infrastructure.gitops_loader import (
    GitOpsLoader,
)


class TestBlueprintRegistryService:
    @pytest.fixture
    def mock_loader(self):
        loader = MagicMock(spec=GitOpsLoader)
        return loader

    def test_get_parsed_blueprint_delegation(self, mock_loader):
        mock_bp = ParsedBlueprintDTO(
            blueprint_id="blueprints/BP_SAMPLE",
            description="Sample blueprint",
            classification=BlueprintClassification(),
            system_classification=SystemClassification(requires_clipboard=False),
            options=BlueprintOptions(),
        )
        mock_loader.parse_blueprint.return_value = mock_bp

        registry = BlueprintRegistryService(gitops_loader=mock_loader)

        # Hiện tại không cache: mỗi lần gọi đều delegate sang loader
        res1 = registry.get_parsed_blueprint("blueprints/BP_SAMPLE")
        assert res1 == mock_bp
        assert mock_loader.parse_blueprint.call_count == 1

        res2 = registry.get_parsed_blueprint("blueprints/BP_SAMPLE")
        assert res2 == mock_bp
        assert mock_loader.parse_blueprint.call_count == 2

    def test_get_multiple_different_blueprints(self, mock_loader):
        bp1 = ParsedBlueprintDTO(
            blueprint_id="blueprints/BP_1",
            description="BP 1",
            classification=BlueprintClassification(),
            system_classification=SystemClassification(requires_clipboard=False),
            options=BlueprintOptions(),
        )
        bp2 = ParsedBlueprintDTO(
            blueprint_id="blueprints/BP_2",
            description="BP 2",
            classification=BlueprintClassification(),
            system_classification=SystemClassification(requires_clipboard=True),
            options=BlueprintOptions(),
        )

        def side_effect(bp_id):
            if bp_id == "blueprints/BP_1":
                return bp1
            elif bp_id == "blueprints/BP_2":
                return bp2
            raise FileNotFoundError(f"Unknown {bp_id}")

        mock_loader.parse_blueprint.side_effect = side_effect

        registry = BlueprintRegistryService(gitops_loader=mock_loader)

        res1 = registry.get_parsed_blueprint("blueprints/BP_1")
        res2 = registry.get_parsed_blueprint("blueprints/BP_2")

        assert res1.blueprint_id == "blueprints/BP_1"
        assert res2.blueprint_id == "blueprints/BP_2"
        assert mock_loader.parse_blueprint.call_count == 2
