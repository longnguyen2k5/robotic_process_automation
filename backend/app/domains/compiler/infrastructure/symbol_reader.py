from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from backend.app.domains.compiler.application.dtos.symbol_dtos import (
    ActionSymbolDTO,
    StepSymbolDTO,
)


class GitOpsSymbolReader:
    """
    Infrastructure Reader đọc và trích xuất dynamic symbols từ GitOps repository.
    Tối ưu hiệu năng bằng cách duyệt đệ quy trên parsed object trong RAM (Zero-Regex string traversal).
    """

    def __init__(self, repo_path: str | Path):
        self.repo_path = Path(repo_path)

    def _extract_placeholders(self, obj: Any) -> set[str]:
        """Duyệt đệ quy nhanh trên Object/Dict đã parse trong RAM để tìm placeholder '{{ var }}'."""
        found: set[str] = set()
        if isinstance(obj, str):
            start = obj.find("{{")
            while start != -1:
                end = obj.find("}}", start + 2)
                if end != -1:
                    token = obj[start + 2 : end].strip()
                    if token.startswith("inputs."):
                        token = token[7:].strip()
                    if token:
                        found.add(token)
                    start = obj.find("{{", end + 2)
                else:
                    break
        elif isinstance(obj, dict):
            for val in obj.values():
                found.update(self._extract_placeholders(val))
        elif isinstance(obj, list):
            for item in obj:
                found.update(self._extract_placeholders(item))
        return found

    def read_step_symbols(self) -> list[StepSymbolDTO]:
        """Quét toàn bộ file Step (.yaml, .yml, .json) trong repository và trích xuất biến placeholder cho with:."""
        if not self.repo_path.exists():
            return []

        symbols: list[StepSymbolDTO] = []
        seen_ids = set()

        # Quét ưu tiên các file trong thư mục steps/
        patterns = ["**/steps/*.yaml", "**/steps/*.yml", "**/steps/*.json"]
        found_files: list[Path] = []
        for pat in patterns:
            found_files.extend(self.repo_path.glob(pat))

        for file_path in found_files:
            if file_path.name.startswith(".") or file_path.name in ("package.json", "tsconfig.json"):
                continue
            symbol = self.read_step_symbol(file_path)
            if symbol and symbol.step_id not in seen_ids:
                seen_ids.add(symbol.step_id)
                symbols.append(symbol)
        return symbols

    def read_step_symbol(self, file_path: Path | str) -> StepSymbolDTO | None:
        """Đọc và trích xuất Symbol của 1 file Step (.yaml/.json) cụ thể."""
        p = Path(file_path)
        if not p.is_absolute():
            p = self.repo_path / p
        if not p.exists() or p.is_dir():
            return None

        try:
            with open(p, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if isinstance(data, dict) and ("type" in data or "step_id" in data):
                stem_rel = str(p.relative_to(self.repo_path).with_suffix("")).replace("\\", "/")
                step_id = data.get("step_id", stem_rel)
                placeholders = self._extract_placeholders(data)

                # Đọc đệ quy Target nếu target là chuỗi tham chiếu file trong inventory
                target_ref = data.get("target")
                if isinstance(target_ref, str) and target_ref.strip():
                    norm_target = target_ref.strip().lstrip("/")
                    target_file = self.repo_path / f"{norm_target}.yaml"
                    if not target_file.exists():
                        target_file = self.repo_path / f"{norm_target}.yml"
                    if target_file.exists() and target_file.is_file():
                        try:
                            with open(target_file, "r", encoding="utf-8") as tf:
                                tdata = yaml.safe_load(tf)
                            if isinstance(tdata, dict):
                                placeholders.update(self._extract_placeholders(tdata))
                        except Exception:
                            pass

                # Đọc đệ quy LaunchConfig nếu có
                launch_cfg_ref = data.get("launch_config") or data.get("config_file")
                if isinstance(launch_cfg_ref, str) and launch_cfg_ref.strip():
                    norm_cfg = launch_cfg_ref.strip().lstrip("/")
                    cfg_file = self.repo_path / f"{norm_cfg}.yaml"
                    if not cfg_file.exists():
                        cfg_file = self.repo_path / f"{norm_cfg}.yml"
                    if cfg_file.exists() and cfg_file.is_file():
                        try:
                            with open(cfg_file, "r", encoding="utf-8") as cf:
                                cdata = yaml.safe_load(cf)
                            if isinstance(cdata, dict):
                                placeholders.update(self._extract_placeholders(cdata))
                        except Exception:
                            pass

                required_vars = sorted(list(placeholders))
                return StepSymbolDTO(
                    step_id=step_id,
                    type=data.get("type", "custom"),
                    description=data.get("description", ""),
                    required_vars=required_vars,
                )
        except Exception:
            return None
        return None

    def read_action_symbols(self) -> list[ActionSymbolDTO]:
        """Quét toàn bộ file Action .yaml trong repository và trích xuất inputs/outputs cho data_mapping:."""
        if not self.repo_path.exists():
            return []

        symbols: list[ActionSymbolDTO] = []
        for file_path in self.repo_path.glob("**/*.yaml"):
            if file_path.name.startswith("."):
                continue
            symbol = self.read_action_symbol(file_path)
            if symbol:
                symbols.append(symbol)
        return symbols

    def read_action_symbol(self, file_path: Path | str) -> ActionSymbolDTO | None:
        """Đọc và trích xuất Symbol của 1 file Action .yaml cụ thể."""
        p = Path(file_path)
        if not p.is_absolute():
            p = self.repo_path / p
        if not p.exists() or p.is_dir():
            return None

        try:
            with open(p, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if isinstance(data, dict) and "action_id" in data:
                action_id = data.get("action_id", p.stem)
                raw_inputs = data.get("inputs", []) or []
                raw_outputs = data.get("outputs", []) or []
                return ActionSymbolDTO(
                    action_id=action_id,
                    description=data.get("description", ""),
                    inputs=list(raw_inputs) if isinstance(raw_inputs, list) else [],
                    outputs=list(raw_outputs) if isinstance(raw_outputs, list) else [],
                )
        except Exception:
            return None
        return None
