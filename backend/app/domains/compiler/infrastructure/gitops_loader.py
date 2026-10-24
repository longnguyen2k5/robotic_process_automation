import json
from enum import IntEnum
from pathlib import Path

import yaml
from backend.app.domains.compiler.application.dtos.parsed_action import (
    ParsedActionDTO,
)
from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
    ActionExecutionNode,
    BlueprintAssertionDTO,
    ParsedBlueprintDTO,
    SystemClassification,
    TerminalActionDTO,
)
from backend.app.domains.compiler.application.dtos.parsed_step import (
    ParsedInterceptorDTO,
    ParsedStepDTO,
)
from backend.app.domains.compiler.domain.schemas.action import ActionSchema
from backend.app.domains.compiler.domain.schemas.blueprint import (
    BlueprintSchema,
    ExecutionOptions,
)


class DfsState(IntEnum):
    VISITING = 1
    VISITED = 2


class GitOpsLoader:
    def __init__(self, gitops_repo_path: str):
        self.repo_path = Path(gitops_repo_path)

    def _get_fallback_id_only(self, blueprint_relative_path: str) -> str | None:
        """Đọc nông file YAML chỉ để lấy fallback_blueprint_id, không parse Pydantic"""
        bp_path = self._resolve_file_path(
            blueprint_relative_path, default_suffix=".yaml"
        )

        with open(bp_path, "r", encoding="utf-8") as f:
            raw_dict = yaml.safe_load(f)

        return raw_dict.get("fallback_blueprint_id")

    def check_cyclic_fallbacks(self, start_blueprint_id: str):
        visited_map: dict[str, DfsState] = {}
        path_trace: list[str] = []

        def dfs(current_bp_id: str):
            state = visited_map.get(current_bp_id, None)

            if state == DfsState.VISITING:
                cycle_path = " -> ".join(path_trace + [current_bp_id])
                raise ValueError(f"Cyclic fallback detected: {cycle_path}")

            if state == DfsState.VISITED:
                return

            visited_map[current_bp_id] = DfsState.VISITING
            path_trace.append(current_bp_id)

            next_fallback_id = self._get_fallback_id_only(current_bp_id)

            if next_fallback_id:
                dfs(next_fallback_id)

            path_trace.pop()
            visited_map[current_bp_id] = DfsState.VISITED

        dfs(start_blueprint_id)

    def parse_blueprint(self, blueprint_relative_path: str) -> ParsedBlueprintDTO:
        self.check_cyclic_fallbacks(blueprint_relative_path)

        bp_path = self._resolve_file_path(
            blueprint_relative_path, default_suffix=".yaml"
        )

        raw_blueprint = self._load_yaml(bp_path, BlueprintSchema)

        bp_exec_options = ExecutionOptions(
            **{
                k: getattr(raw_blueprint.options, k)
                for k in ExecutionOptions.model_fields
                if hasattr(raw_blueprint.options, k)
            }
        )

        init_nodes = []
        for action in raw_blueprint.actions.init:
            effective_opts = action.options or bp_exec_options
            parsed_action = self.parse_action(action.action_id, effective_opts)
            compensation_action = (
                self.parse_action(action.compensate.action_id, effective_opts)
                if action.compensate
                else None
            )
            if compensation_action:
                compensation_node = TerminalActionDTO(
                    name=action.compensate.name,
                    stage=action.stage,
                    action_id=action.compensate.action_id,
                    parsed_action=compensation_action,
                    data_mapping=action.compensate.data_mapping,
                    options_override=action.compensate.options or effective_opts,
                )

            action_node = ActionExecutionNode(
                name=action.name,
                stage=action.stage,
                action_id=action.action_id,
                parsed_action=parsed_action,
                data_mapping=action.data_mapping,
                when=action.when,
                on_error=action.on_error,
                rollback_behavior=action.rollback_behavior,
                compensation_node=compensation_node if action.compensate else None,
                options=action.options,
            )
            init_nodes.append(action_node)

        process_nodes = []
        for action in raw_blueprint.actions.process:
            effective_opts = action.options or bp_exec_options
            parsed_action = self.parse_action(action.action_id, effective_opts)
            compensation_action = (
                self.parse_action(action.compensate.action_id, effective_opts)
                if action.compensate
                else None
            )
            if compensation_action:
                compensation_node = TerminalActionDTO(
                    name=action.compensate.name,
                    stage=action.stage,
                    action_id=action.compensate.action_id,
                    parsed_action=compensation_action,
                    data_mapping=action.compensate.data_mapping,
                    options_override=action.compensate.options or effective_opts,
                )

            action_node = ActionExecutionNode(
                name=action.name,
                stage=action.stage,
                action_id=action.action_id,
                parsed_action=parsed_action,
                data_mapping=action.data_mapping,
                when=action.when,
                on_error=action.on_error,
                rollback_behavior=action.rollback_behavior,
                compensation_node=compensation_node if action.compensate else None,
                options=action.options,
            )
            process_nodes.append(action_node)

        end_nodes = []
        for action in raw_blueprint.actions.end:
            effective_opts = action.options or bp_exec_options
            parsed_action = self.parse_action(action.action_id, effective_opts)
            compensation_action = (
                self.parse_action(action.compensate.action_id, effective_opts)
                if action.compensate
                else None
            )
            if compensation_action:
                compensation_node = TerminalActionDTO(
                    name=action.compensate.name,
                    stage=action.stage,
                    action_id=action.compensate.action_id,
                    parsed_action=compensation_action,
                    data_mapping=action.compensate.data_mapping,
                    options_override=action.compensate.options or effective_opts,
                )

            action_node = ActionExecutionNode(
                name=action.name,
                stage=action.stage,
                action_id=action.action_id,
                parsed_action=parsed_action,
                data_mapping=action.data_mapping,
                when=action.when,
                on_error=action.on_error,
                rollback_behavior=action.rollback_behavior,
                compensation_node=compensation_node if action.compensate else None,
                options=action.options,
            )
            end_nodes.append(action_node)

        return ParsedBlueprintDTO(
            blueprint_id=raw_blueprint.blueprint_id,
            description=raw_blueprint.description,
            inputs=raw_blueprint.inputs,
            outputs=raw_blueprint.outputs,
            classification=raw_blueprint.classification,
            system_classification=SystemClassification(
                requires_clipboard=self._determine_clipboard_requirement(
                    init_nodes + process_nodes + end_nodes
                )
            ),
            options=raw_blueprint.options,
            fallback_blueprint_id=raw_blueprint.fallback_blueprint_id,  # Lazy loading for temporal
            init_nodes=init_nodes,
            process_nodes=process_nodes,
            end_nodes=end_nodes,
            assertions=[
                BlueprintAssertionDTO(that=a.that, fail_msg=a.fail_msg)
                for a in raw_blueprint.assertions
            ],
        )

    def _determine_clipboard_requirement(
        self, action_nodes: list[ActionExecutionNode]
    ) -> bool:
        for node in action_nodes:
            if node.parsed_action.steps:
                for step in node.parsed_action.steps:
                    if step.raw_step_dict.get("type") == "clipboard" or (
                        step.raw_step_dict.get("type") == "keypress"
                        and any(
                            key in step.raw_step_dict.get("keys", [])
                            for key in [
                                "Control+C",
                                "Ctrl+C",
                                "Command+C",
                                "Cmd+C",
                                "Control+V",
                                "Ctrl+V",
                                "Command+V",
                                "Cmd+V",
                            ]
                        )
                    ):
                        return True
        return False

    def load_raw_inventory_file(
        self, inventory_relative_path: str | Path
    ) -> dict:
        """
        Đọc file cấu hình hoặc định vị thô từ thư mục inventory/ (Target hoặc LaunchConfig).
        BẮT BUỘC 100% định dạng file phải là YAML (.yaml hoặc .yml).
        """
        file_path = self._resolve_file_path(
            inventory_relative_path, default_suffix=".yaml"
        )
        return self._load_file_raw(file_path)

    def parse_action(
        self,
        action_relative_path: str,
        options: ExecutionOptions | None = None,
    ) -> ParsedActionDTO:

        act_path = self._resolve_file_path(action_relative_path, default_suffix=".yaml")

        raw_action = self._load_yaml(act_path, ActionSchema)

        parsed_steps = []
        for step in raw_action.steps:
            step_file = self._resolve_file_path(step.step_id, default_suffix=".yaml")
            raw_step_dict = self._load_file_raw(step_file)

            raw_target_dict = None
            raw_launch_config_dict = None

            # 1. Đệ quy nạp raw Launch Config nếu là app_launch
            launch_cfg_ref = raw_step_dict.get("launch_config") or raw_step_dict.get(
                "config_file"
            )
            if isinstance(launch_cfg_ref, str) and launch_cfg_ref.strip():
                try:
                    raw_launch_config_dict = self.load_raw_inventory_file(
                        launch_cfg_ref
                    )
                except Exception as e:
                    raise FileNotFoundError(
                        f"❌ Không tìm thấy file LaunchConfig '{launch_cfg_ref}' được tham chiếu trong step '{step.step_id}': {e}"
                    ) from e

            # 2. Đệ quy nạp raw Target nếu step có tham chiếu target là đường dẫn file
            target_ref = raw_step_dict.get("target")
            if isinstance(target_ref, str) and target_ref.strip():
                try:
                    raw_target_dict = self.load_raw_inventory_file(target_ref)
                except FileNotFoundError:
                    raw_target_dict = None

            parsed_step = ParsedStepDTO(
                step_order=step.step_order,
                step_id=step.step_id,
                raw_step_dict=raw_step_dict,
                raw_with_vars=step.with_vars,
                assign_to=step.assign_to,
                register_with=step.register_with,
                is_commit=step.is_commit,
                when=step.when,
                failed_when=step.failed_when,
                loop=step.loop,
                loop_control=step.loop_control,
                raw_target_dict=raw_target_dict,
                raw_launch_config_dict=raw_launch_config_dict,
            )
            parsed_steps.append(parsed_step)

        parsed_interceptors = []
        for interceptor in raw_action.interceptors:
            interceptor_file = self._resolve_file_path(
                interceptor.step_id, default_suffix=".yaml"
            )
            raw_step_dict = self._load_file_raw(interceptor_file)

            raw_target_dict = None
            target_ref = raw_step_dict.get("target")
            if isinstance(target_ref, str) and target_ref.strip():
                try:
                    raw_target_dict = self.load_raw_inventory_file(target_ref)
                except FileNotFoundError:
                    raw_target_dict = None

            parsed_interceptor = ParsedInterceptorDTO(
                step_id=interceptor.step_id,
                raw_step_dict=raw_step_dict,
                raw_with_vars=interceptor.with_vars,
                raw_target_dict=raw_target_dict,
            )
            parsed_interceptors.append(parsed_interceptor)

        return ParsedActionDTO(
            action_id=raw_action.action_id,
            options=options or ExecutionOptions(),
            steps=parsed_steps,
            assertions=raw_action.assertions,
            outputs=raw_action.outputs,
            mock_outputs=raw_action.mock_outputs,
            interceptors=parsed_interceptors,
        )

    def _resolve_file_path(
        self, relative_path: str | Path, default_suffix: str = ".yaml"
    ) -> Path:
        """
        Tìm đường dẫn file YAML trong GitOps repo.
        BẮT BUỘC 100% định dạng file phải là YAML (.yaml hoặc .yml). Cấm tuyệt đối các định dạng khác.
        """
        p = Path(relative_path)

        # Chặn ngay lập tức nếu người dùng truyền file không phải YAML
        if p.suffix and p.suffix not in (".yaml", ".yml"):
            raise ValueError(
                f"❌ Định dạng file không hợp lệ: '{p.name}'. Tất cả file kịch bản trong GitOps bắt buộc phải có đuôi .yaml hoặc .yml."
            )

        def _try_candidates(candidate_path: Path) -> Path | None:
            if candidate_path.suffix in (".yaml", ".yml"):
                candidates = [candidate_path]
            else:
                candidates = [
                    candidate_path.with_suffix(".yaml"),
                    candidate_path.with_suffix(".yml"),
                ]

            for cand in candidates:
                direct = self.repo_path / cand
                if direct.exists():
                    return direct

            str_cand = str(candidate_path).replace("\\", "/")
            if "test_gitops/" in str_cand:
                trimmed_str = str_cand.split("test_gitops/", 1)[1]
                trimmed_p = Path(trimmed_str)
                if trimmed_p.suffix in (".yaml", ".yml"):
                    trimmed_candidates = [trimmed_p]
                else:
                    trimmed_candidates = [
                        trimmed_p.with_suffix(".yaml"),
                        trimmed_p.with_suffix(".yml"),
                    ]
                for cand in trimmed_candidates:
                    if (self.repo_path / cand).exists():
                        return self.repo_path / cand
            return None

        resolved = _try_candidates(p)
        if resolved:
            return resolved

        raise FileNotFoundError(f"❌ Không tìm thấy file: {self.repo_path / p}")

    def _load_yaml(self, file_path: Path, schema_class):
        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return schema_class(**data)

    def _load_file_raw(self, file_path: Path) -> dict:
        with open(file_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
