from backend.app.domains.compiler.application.blueprint_registry_service import (
    BlueprintRegistryService,
)
from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
    ParsedBlueprintDTO,
)
from temporalio import activity


class CompilerActivities:
    def __init__(self, registry_service: BlueprintRegistryService):
        # Tiêm service bạn vừa viết vào đây
        self.registry = registry_service

    @activity.defn(name="compile_blueprint_activity")
    async def compile_blueprint_activity(self, blueprint_id: str) -> ParsedBlueprintDTO:
        """
        Nhiệm vụ: Đọc toàn bộ file YAML, giải quyết Fallback, đúc DTO.
        Vì sao phải để trong Activity? Vì Temporal CẤM Workflow đọc file ổ cứng.
        """
        activity.logger.info(f"Đang biên dịch Blueprint: {blueprint_id}")

        try:
            # Hàm này của bạn đã lo hết I/O, Cache, Cyclic Check và Validation
            parsed_blueprint = self.registry.get_parsed_blueprint(blueprint_id)

            activity.logger.info(f"✅ Biên dịch thành công Blueprint: {blueprint_id}")
            return parsed_blueprint

        except FileNotFoundError as e:
            activity.logger.error(f"❌ Không tìm thấy file YAML: {e}")
            raise  # Ném lỗi để Workflow biết mà dừng ngay lập tức (Fail-Fast)

        except Exception as e:
            activity.logger.error(f"❌ Lỗi cấu trúc/cú pháp YAML: {e}")
            raise
