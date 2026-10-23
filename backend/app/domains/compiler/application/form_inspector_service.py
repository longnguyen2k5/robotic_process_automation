from typing import Any
from backend.app.domains.compiler.application.blueprint_registry_service import BlueprintRegistryService

class FormInspectorService:
    def __init__(self, registry_service: BlueprintRegistryService):
        self.registry = registry_service

    def inspect_blueprint(self, blueprint_id: str) -> dict[str, Any]:
        """Lấy thông số inputs từ Blueprint DTO để Frontend vẽ Form"""
        
        # 1. Lấy thẳng DTO (Đã cache sẵn, không cần Regex, không cần đọc lại file)
        blueprint = self.registry.get_parsed_blueprint(blueprint_id)

        # 2. Sinh định dạng Form dựa trên mảng `inputs`
        form_fields = []
        for field_name in blueprint.inputs:
            # Đoán kiểu cơ bản để UI hiển thị chuẩn (ẩn mật khẩu, bàn phím số...)
            field_type = "text"
            lower_name = field_name.lower()
            
            if "password" in lower_name or "secret" in lower_name:
                field_type = "password"
            elif "email" in lower_name:
                field_type = "email"
            elif "url" in lower_name or "link" in lower_name:
                field_type = "url"
            elif "amount" in lower_name or "quantity" in lower_name:
                field_type = "number"

            form_fields.append({
                "name": field_name,
                "label": field_name.replace("_", " ").title(),
                "type": field_type,
                "required": True, # Theo mặc định mọi biến khai báo trong YAML đều bắt buộc
                "placeholder": f"Nhập {field_name}..."
            })

        # 3. Trả về metadata và cấu hình form
        return {
            "blueprint_id": blueprint.blueprint_id,
            "form_fields": form_fields,
        }