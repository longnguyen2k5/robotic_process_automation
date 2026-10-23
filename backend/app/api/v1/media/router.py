from __future__ import annotations

import mimetypes
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import FileResponse

from backend.app.api.dependencies.storage import get_storage_service
from backend.app.infrastructure.storage.base_storage import BaseStorageService

router = APIRouter(prefix="/media", tags=["Audit Artifacts & Assets"])


@router.get(
    "/screenshots/{filepath:path}",
    summary="Tải hoặc xem ảnh chụp màn hình (Screenshot) audit",
    description="Phục vụ ảnh chụp màn hình được sinh ra bởi PlaywrightExecutor (khi action thất bại hoặc kết thúc action).",
)
def get_screenshot(
    filepath: str,
    storage: BaseStorageService = Depends(get_storage_service),
):
    try:
        file_path = storage.get_file_path(category="audit", relative_path=filepath)
    except PermissionError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err

    return FileResponse(path=file_path, media_type="image/png")


@router.get(
    "/traces/{filepath:path}",
    summary="Tải file Playwright Trace (.zip) phục vụ Trace Viewer",
    description="Phục vụ file trace.zip được thu thập bởi Playwright Tracing trong ActionActivities.",
)
def get_trace_file(
    filepath: str,
    storage: BaseStorageService = Depends(get_storage_service),
):
    try:
        file_path = storage.get_file_path(category="audit", relative_path=filepath)
    except PermissionError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err

    return FileResponse(
        path=file_path,
        media_type="application/zip",
        filename=file_path.name,
    )


@router.get(
    "/videos/{filepath:path}",
    summary="Tải hoặc xem video (.mp4/.webm/.webp) audit phiên làm việc",
    description="Phục vụ file video/animation quay màn hình được lưu trong StorageService.",
)
def get_video_file(
    filepath: str,
    storage: BaseStorageService = Depends(get_storage_service),
):
    try:
        file_path = storage.get_file_path(category="audit", relative_path=filepath)
    except PermissionError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err

    ext = file_path.suffix.lower()
    if ext == ".webm":
        media_type = "video/webm"
    elif ext == ".webp":
        media_type = "image/webp"
    else:
        media_type = "video/mp4"

    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=file_path.name,
    )


@router.get(
    "/artifacts/{filepath:path}",
    summary="Tải artifact audit theo đường dẫn lưu trữ",
    description="Phục vụ bất kỳ file artifact audit nào được lưu trong StorageService.",
)
def get_raw_artifact(
    filepath: str,
    storage: BaseStorageService = Depends(get_storage_service),
):
    try:
        file_path = storage.get_file_path(category="audit", relative_path=filepath)
    except PermissionError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err

    return FileResponse(path=file_path)


@router.get(
    "/assets/{filepath:path}",
    summary="Tải hoặc xem file ảnh mẫu / media asset (OpenCV Template, OCR Fonts)",
    description="Phục vụ file ảnh mẫu được lưu trong StorageService category='assets'.",
)
def get_asset_file(
    filepath: str,
    storage: BaseStorageService = Depends(get_storage_service),
):
    clean_path = filepath.removeprefix("assets/").removeprefix("assets://")
    try:
        file_path = storage.get_file_path(category="assets", relative_path=clean_path)
    except PermissionError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy asset media tại '{clean_path}' trong storage.",
        ) from err

    mime_type, _ = mimetypes.guess_type(str(file_path))
    return FileResponse(
        path=file_path,
        media_type=mime_type or "image/png",
        filename=file_path.name,
    )


@router.post(
    "/assets/upload",
    summary="Tải lên file ảnh mẫu (Template Image) vào Storage Assets",
    description="Lưu file ảnh mẫu template OpenCV vào Storage category='assets', không lưu trong GitOps repo.",
)
async def upload_asset_file(
    file: UploadFile = File(..., description="File ảnh mẫu PNG/JPG/WEBP"),
    subpath: str = Form("targets", description="Thư mục con phân loại trong assets"),
    storage: BaseStorageService = Depends(get_storage_service),
):
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tên file không hợp lệ.",
        )

    clean_filename = file.filename.replace(" ", "_").lower()
    clean_subpath = subpath.strip("/\\").replace("\\", "/")
    target_rel_path = f"{clean_subpath}/{clean_filename}" if clean_subpath else clean_filename

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File tải lên rỗng (0 bytes).",
        )

    stored_rel_path = await storage.upload_file(
        category="assets",
        relative_path=target_rel_path,
        content_or_file=content,
    )

    return {
        "status": "success",
        "relative_path": stored_rel_path,
        "url": f"/api/v1/media/assets/{stored_rel_path}",
        "filename": clean_filename,
        "size_bytes": len(content),
    }
