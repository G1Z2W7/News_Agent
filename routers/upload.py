from datetime import datetime
from pathlib import Path
import struct
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from models.users import User
from schemas.upload import DocumentUploadResponse, ImageUploadResponse
from utils.auth import get_current_user
from utils.response import success_response

router = APIRouter(prefix="/api/upload", tags=["upload"])

ALLOWED_IMAGE_SUFFIXES = [".jpg", ".jpeg", ".png", ".gif", ".webp"]
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
}
MAX_IMAGE_SIZE = 1024 * 1024 * 5
MIN_ANALYZABLE_IMAGE_SIDE = 11

ALLOWED_DOCUMENT_SUFFIXES = [".txt", ".md", ".pdf", ".docx"]
DOCUMENT_CONTENT_TYPES_BY_SUFFIX = {
    ".txt": {
        "text/plain",
        "application/octet-stream",
        "binary/octet-stream",
    },
    ".md": {
        "text/markdown",
        "text/x-markdown",
        "application/markdown",
        "application/x-markdown",
        "text/plain",
        "application/octet-stream",
        "binary/octet-stream",
    },
    ".pdf": {
        "application/pdf",
        "application/x-pdf",
        "application/acrobat",
        "application/octet-stream",
        "binary/octet-stream",
    },
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
        "binary/octet-stream",
    },
}
MAX_DOCUMENT_SIZE = 1024 * 1024 * 20

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPLOAD_ROOT = PROJECT_ROOT / "uploads"
IMAGE_ROOT = UPLOAD_ROOT / "images"
DOCUMENT_ROOT = UPLOAD_ROOT / "documents"


def _read_image_size(file_bytes: bytes, suffix: str) -> tuple[int, int] | None:
    if suffix == ".png" and file_bytes.startswith(b"\x89PNG\r\n\x1a\n") and len(file_bytes) >= 24:
        return struct.unpack(">II", file_bytes[16:24])

    if suffix == ".gif" and file_bytes[:6] in {b"GIF87a", b"GIF89a"} and len(file_bytes) >= 10:
        return struct.unpack("<HH", file_bytes[6:10])

    if suffix in {".jpg", ".jpeg"} and file_bytes.startswith(b"\xff\xd8"):
        index = 2
        while index + 9 < len(file_bytes):
            if file_bytes[index] != 0xFF:
                index += 1
                continue
            marker = file_bytes[index + 1]
            index += 2
            if marker in {0xD8, 0xD9}:
                continue
            if index + 2 > len(file_bytes):
                return None
            segment_length = struct.unpack(">H", file_bytes[index:index + 2])[0]
            if segment_length < 2 or index + segment_length > len(file_bytes):
                return None
            if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                height = struct.unpack(">H", file_bytes[index + 3:index + 5])[0]
                width = struct.unpack(">H", file_bytes[index + 5:index + 7])[0]
                return width, height
            index += segment_length

    if suffix == ".webp" and file_bytes.startswith(b"RIFF") and file_bytes[8:12] == b"WEBP" and len(file_bytes) >= 30:
        chunk_type = file_bytes[12:16]
        if chunk_type == b"VP8X" and len(file_bytes) >= 30:
            width = int.from_bytes(file_bytes[24:27], "little") + 1
            height = int.from_bytes(file_bytes[27:30], "little") + 1
            return width, height
        if chunk_type == b"VP8 " and len(file_bytes) >= 30:
            width = struct.unpack("<H", file_bytes[26:28])[0] & 0x3FFF
            height = struct.unpack("<H", file_bytes[28:30])[0] & 0x3FFF
            return width, height
        if chunk_type == b"VP8L" and len(file_bytes) >= 25:
            bits = int.from_bytes(file_bytes[21:25], "little")
            width = (bits & 0x3FFF) + 1
            height = ((bits >> 14) & 0x3FFF) + 1
            return width, height

    return None


def _validate_image_file(file: UploadFile, file_bytes: bytes) -> str:
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_IMAGE_SUFFIXES:
        raise HTTPException(status_code=400, detail="仅支持 jpg、jpeg、png、gif、webp 格式图片")
    if file.content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="文件类型错误，请上传图片文件")
    if not file_bytes:
        raise HTTPException(status_code=400, detail="文件内容不能为空")
    if len(file_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小不能超过 5MB")

    image_size = _read_image_size(file_bytes, suffix)
    if not image_size:
        raise HTTPException(status_code=400, detail="图片文件内容无效或无法识别尺寸")
    width, height = image_size
    if width < MIN_ANALYZABLE_IMAGE_SIDE or height < MIN_ANALYZABLE_IMAGE_SIDE:
        raise HTTPException(status_code=400, detail=f"图片宽高必须都不小于 {MIN_ANALYZABLE_IMAGE_SIDE}px")

    return suffix


def _validate_document_file(file: UploadFile, file_bytes: bytes) -> str:
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_DOCUMENT_SUFFIXES:
        raise HTTPException(status_code=400, detail="仅支持 txt、md、pdf、docx 格式文档")
    content_type = (file.content_type or "").strip().lower()
    allowed_content_types = DOCUMENT_CONTENT_TYPES_BY_SUFFIX.get(suffix, set())
    if content_type and content_type not in allowed_content_types:
        raise HTTPException(status_code=400, detail="文件类型错误，请上传文档文件")
    if not file_bytes:
        raise HTTPException(status_code=400, detail="文件内容不能为空")
    if len(file_bytes) > MAX_DOCUMENT_SIZE:
        raise HTTPException(status_code=400, detail="文件大小不能超过 20MB")

    return suffix


def _build_image_relative_url(date_path: str, filename: str) -> str:
    return f"/uploads/images/{date_path}/{filename}".replace("\\", "/")


def _build_document_relative_url(date_path: str, filename: str) -> str:
    return f"/uploads/documents/{date_path}/{filename}".replace("\\", "/")


@router.post("/image")
async def upload_image(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
):
    file_bytes = await file.read()
    suffix = _validate_image_file(file, file_bytes)

    date_path = datetime.now().strftime("%Y%m%d")
    target_dir = IMAGE_ROOT / date_path
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{datetime.now().strftime('%H%M%S')}_{uuid4().hex}{suffix}"
    target_path = target_dir / filename
    target_path.write_bytes(file_bytes)

    relative_url = _build_image_relative_url(date_path, filename)
    base_url = str(request.base_url).rstrip("/")
    full_url = f"{base_url}{relative_url}"

    data = ImageUploadResponse(
        url=full_url,
        path=relative_url,
        filename=filename,
        size=len(file_bytes),
        mime_type=file.content_type,
    )

    return success_response(message="图片上传成功", data=data)


@router.post("/document")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
):
    file_bytes = await file.read()
    suffix = _validate_document_file(file, file_bytes)

    date_path = datetime.now().strftime("%Y%m%d")
    target_dir = DOCUMENT_ROOT / date_path
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{datetime.now().strftime('%H%M%S')}_{uuid4().hex}{suffix}"
    target_path = target_dir / filename
    target_path.write_bytes(file_bytes)

    relative_url = _build_document_relative_url(date_path, filename)
    base_url = str(request.base_url).rstrip("/")
    full_url = f"{base_url}{relative_url}"

    data = DocumentUploadResponse(
        url=full_url,
        path=relative_url,
        filename=filename,
        size=len(file_bytes),
        mime_type=file.content_type or "application/octet-stream",
    )

    return success_response(message="文档上传成功", data=data)
