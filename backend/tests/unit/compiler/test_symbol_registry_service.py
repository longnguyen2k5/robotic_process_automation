from pathlib import Path
from unittest.mock import MagicMock

import pytest

from backend.app.domains.compiler.application.dtos.symbol_dtos import (
    ActionSymbolDTO,
    StepSymbolDTO,
)
from backend.app.domains.compiler.application.symbol_registry_service import (
    SymbolRegistryService,
)
from backend.app.domains.compiler.infrastructure.symbol_reader import (
    GitOpsSymbolReader,
)


class TestGitOpsSymbolReader:
    def test_extract_placeholders_from_obj(self):
        reader = GitOpsSymbolReader(repo_path="/tmp")
        raw_obj = {
            "name": "test",
            "url": "https://example.com/{{ inputs.domain }}",
            "nested": {
                "values": ["{{ customer_name }}", "{{ inputs.phone }}"],
                "static": 123,
            },
        }
        extracted = reader._extract_placeholders(raw_obj)
        assert extracted == {"domain", "customer_name", "phone"}

    def test_read_step_symbol_from_file(self, tmp_path: Path):
        step_file = tmp_path / "STEP_TEST.json"
        step_file.write_text(
            '{"step_id": "domains/test/steps/STEP_TEST", "type": "fill", "description": "Test Step", "target": {"value": "{{ inputs.field_val }}"}}',
            encoding="utf-8",
        )
        reader = GitOpsSymbolReader(repo_path=tmp_path)
        symbol = reader.read_step_symbol(step_file)
        assert symbol is not None
        assert symbol.step_id == "domains/test/steps/STEP_TEST"
        assert symbol.type == "fill"
        assert symbol.required_vars == ["field_val"]

    def test_read_action_symbol_from_file(self, tmp_path: Path):
        action_file = tmp_path / "ACTION_TEST.yaml"
        action_file.write_text(
            """
action_id: domains/test/actions/ACTION_TEST
description: "Test Action"
inputs:
  - user_id
  - order_id
outputs:
  - status_code
steps: []
""",
            encoding="utf-8",
        )
        reader = GitOpsSymbolReader(repo_path=tmp_path)
        symbol = reader.read_action_symbol(action_file)
        assert symbol is not None
        assert symbol.action_id == "domains/test/actions/ACTION_TEST"
        assert symbol.inputs == ["user_id", "order_id"]
        assert symbol.outputs == ["status_code"]


class TestSymbolRegistryService:
    def test_caching_and_invalidation(self):
        mock_reader = MagicMock(spec=GitOpsSymbolReader)
        mock_reader.read_step_symbols.return_value = [
            StepSymbolDTO(
                step_id="domains/pizza/steps/STEP_FILL_INPUT",
                type="fill",
                description="Fill",
                required_vars=["label", "input_val"],
            )
        ]
        mock_reader.read_action_symbols.return_value = [
            ActionSymbolDTO(
                action_id="domains/pizza/actions/FILL_FORM",
                description="Fill Form",
                inputs=["customer_name", "phone", "email"],
                outputs=["text_banner"],
            )
        ]

        service = SymbolRegistryService(symbol_reader=mock_reader)

        # First call loads from reader
        steps1 = service.get_step_symbols()
        assert len(steps1) == 1
        assert mock_reader.read_step_symbols.call_count == 1

        # Second call returns from cache
        steps2 = service.get_step_symbols()
        assert len(steps2) == 1
        assert mock_reader.read_step_symbols.call_count == 1

        # Invalidate steps
        service.invalidate_cache("steps")
        steps3 = service.get_step_symbols()
        assert len(steps3) == 1
        assert mock_reader.read_step_symbols.call_count == 2

        # Actions caching
        actions1 = service.get_action_symbols()
        assert len(actions1) == 1
        assert mock_reader.read_action_symbols.call_count == 1

        action_sym = service.get_action_symbol("domains/pizza/actions/FILL_FORM")
        assert action_sym is not None
        assert action_sym.inputs == ["customer_name", "phone", "email"]
        assert mock_reader.read_action_symbols.call_count == 1

        # Invalidate all
        service.invalidate_cache("all")
        service.get_action_symbols()
        assert mock_reader.read_action_symbols.call_count == 2
