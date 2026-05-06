from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, UploadFile, HTTPException, Request, File, Depends

from models.users import User
from schemas.upload import ImageUploadResponse
from utils.auth import get_current_user
from utils.response import success_response

router = APIRouter(prefix="/api/upload", tags=["upload"])

ALLOWED_IMAGE_SUFFIXES = [".jpg", ".jpeg", ".png", ".gif",".webp"]
ALLOWED_IAMGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
}
MAX_IMAGE_SIZE = 1024 * 1024 * 5  # 5MB
PROJECT_ROOT=Path(__file__).resolve().parent.parent
UPLOAD_ROOT=PROJECT_ROOT / "uploads"
IMAGE_ROOT=UPLOAD_ROOT / "images"

def _validate_iamge_file(file:UploadFile,file_bytes:bytes):
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")
    suffix=Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_IMAGE_SUFFIXES:
        raise HTTPException(status_code=400, detail="仅支持 jpg、jpeg、png、gif、webp 格式图片")
    if file.content_type not in ALLOWED_IAMGE_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="文件类型错误，请上传图片文件")
    if not file_bytes:
        raise HTTPException(status_code=400, detail="文件内容不能为空")
    if len(file_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小不能超过 5MB")

    return suffix

def _buile_relative_url(dare_path_path:str,filename:str):
    return f"/uploads/images/{dare_path_path}/{filename}".replace("\\","/")

@router.post("/image")
async def upload_image(
        request:Request,
        file:UploadFile=File(...),
        user:User=Depends(get_current_user),
):
    file_bytes = await file.read()
    suffix=_validate_iamge_file(file,file_bytes)

    data_path=datetime.now().strftime("%Y%m%d")
    target_dir=IMAGE_ROOT/data_path
    target_dir.mkdir(parents=True,exist_ok=True)

    filename=f"{datetime.now().strftime('%H%M%S')}_{uuid4().hex}{suffix}"
    target_path=target_dir/filename
    target_path.write_bytes(file_bytes)

    relative_url = _buile_relative_url(data_path, filename)
    base_url = str(request.base_url).rstrip("/")
    full_url = f"{base_url}{relative_url}"

    data = ImageUploadResponse(
        url=full_url,
        path=relative_url,
        filename=filename,
        size=len(file_bytes),
    )

    return success_response(message="图片上传成功", data=data)



