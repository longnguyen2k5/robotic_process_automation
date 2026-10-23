from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StartupProbe(BaseModel):
    """
    Cấu hình kiểm tra trạng thái khởi động thành công của Desktop App (tương tự k8s startupProbe).
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    window_title_pattern: str | None = Field(
        None,
        alias="windowTitlePattern",
        description="Mẫu Regex nhận diện tiêu đề cửa sổ chính khi ứng dụng đã sẵn sàng",
    )
    process_name: str | None = Field(
        None,
        alias="processName",
        description="Tên tiến trình cần xuất hiện trong OS (vd: 'saplogon.exe')",
    )
    initial_delay_seconds: float = Field(
        default=0.0,
        ge=0.0,
        alias="initialDelaySeconds",
        description="Thời gian chờ ban đầu trước khi thăm dò (giây)",
    )
    period_seconds: float = Field(
        default=1.0,
        gt=0.0,
        alias="periodSeconds",
        description="Chu kỳ lặp lại việc thăm dò (giây)",
    )
    timeout_seconds: float = Field(
        default=15.0,
        gt=0.0,
        alias="timeoutSeconds",
        description="Thời gian tối đa để chờ app sẵn sàng trước khi timeout (giây)",
    )
    failure_threshold: int = Field(
        default=3,
        ge=1,
        alias="failureThreshold",
        description="Số lần thất bại liên tiếp trước khi xác định probe thất bại",
    )

    @field_validator("window_title_pattern", "process_name", mode="before")
    @classmethod
    def trim_probe_strings(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            return v if v else None
        return v


class AppLifecycleHook(BaseModel):
    """
    Hook thực thi hành động trong các giai đoạn vòng đời ứng dụng.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    action: Literal["maximize", "minimize", "bring_to_front", "send_keys"] | None = (
        Field(
            None,
            description="Hành động nhanh thực thi trong hook",
        )
    )
    keys: list[str] = Field(
        default_factory=list,
        description="Phím / tổ hợp phím nếu action='send_keys'",
    )

    @field_validator("keys", mode="before")
    @classmethod
    def trim_keys(cls, v: Any) -> Any:
        if isinstance(v, list):
            return [
                item.strip() for item in v if isinstance(item, str) and item.strip()
            ]
        return v


class AppLifecycle(BaseModel):
    """
    Cấu hình vòng đời ứng dụng theo chuẩn k8s lifecycle (postStart, preStop).
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    post_start: AppLifecycleHook | None = Field(
        None,
        alias="postStart",
        description="Hook thực thi ngay sau khi tiến trình được khởi chạy",
    )
    pre_stop: AppLifecycleHook | None = Field(
        None,
        alias="preStop",
        description="Hook thực thi trước khi tiến trình bị thu hồi/dọn dẹp bởi resource stack",
    )


class AppLaunchConfig(BaseModel):
    """
    Schema cấu hình khởi chạy ứng dụng Desktop theo chuẩn Kubernetes container spec.
    Lưu dưới dạng file YAML độc lập trong thư mục GitOps inventory (vd: 'launch_configs/SAP_LOGON.yaml').

    Lưu ý bảo mật: Tuyệt đối không hỗ trợ các trường privileged hay security_context
    để ngăn chặn RCE và leo thang đặc quyền trên máy chủ.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    config_id: str = Field(
        ...,
        min_length=1,
        description="Đường dẫn hoặc mã định danh của cấu hình khởi chạy trong GitOps repo",
    )
    command: list[str] = Field(
        ...,
        min_length=1,
        description="Lệnh thực thi / Đường dẫn file thực thi .exe (tương đương k8s command / entrypoint)",
    )
    args: list[str] = Field(
        default_factory=list,
        description="Danh sách đối số truyền cho lệnh (tương đương k8s args)",
    )
    working_dir: str | None = Field(
        None,
        alias="workingDir",
        description="Thư mục làm việc khi khởi chạy (tương đương k8s workingDir)",
    )
    env: dict[str, str] = Field(
        default_factory=dict,
        description="Các biến môi trường truyền cho tiến trình (tương đương k8s env)",
    )

    # Các trường mở rộng chuẩn k8s (Optional)
    startup_probe: StartupProbe | None = Field(
        None,
        alias="startupProbe",
        description="Cấu hình kiểm tra trạng thái khởi động thành công của app",
    )
    lifecycle: AppLifecycle | None = Field(
        None,
        alias="lifecycle",
        description="Cấu hình hook vòng đời ứng dụng (postStart, preStop)",
    )

    @field_validator("config_id", mode="before")
    @classmethod
    def trim_config_id(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            if not v:
                raise ValueError(
                    "❌ 'config_id' không được để trống hoặc chỉ chứa khoảng trắng."
                )
        return v

    @field_validator("command", mode="before")
    @classmethod
    def trim_command(cls, v: Any) -> Any:
        if isinstance(v, list):
            trimmed = []
            for item in v:
                if isinstance(item, str):
                    s = item.strip()
                    if not s:
                        raise ValueError(
                            "❌ Mỗi phần tử trong 'command' không được để trống hoặc chỉ chứa khoảng trắng."
                        )
                    trimmed.append(s)
                else:
                    trimmed.append(item)
            return trimmed
        return v

    @field_validator("args", mode="before")
    @classmethod
    def trim_args(cls, v: Any) -> Any:
        if isinstance(v, list):
            trimmed = []
            for item in v:
                if isinstance(item, str):
                    trimmed.append(item.strip())
                else:
                    trimmed.append(item)
            return trimmed
        return v

    @field_validator("working_dir", mode="before")
    @classmethod
    def trim_working_dir(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            return v if v else None
        return v

    @field_validator("env", mode="before")
    @classmethod
    def trim_env(cls, v: Any) -> Any:
        if isinstance(v, dict):
            trimmed = {}
            for k, val in v.items():
                if isinstance(k, str):
                    k_str = k.strip()
                    if not k_str:
                        raise ValueError(
                            "❌ Tên biến môi trường (env key) không được để trống."
                        )
                else:
                    k_str = str(k)
                val_str = val.strip() if isinstance(val, str) else str(val)
                trimmed[k_str] = val_str
            return trimmed
        return v
