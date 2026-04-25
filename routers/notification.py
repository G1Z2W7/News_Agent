from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from config.db_conf import get_db
from crud import notification
from models.users import User
from schemas.notification import (
    NotificationItemResponse,
    NotificationListResponse,
    NotificationUnreadCountResponse,
)
from utils.auth import get_current_user
from utils.response import success_response


### 9.2 创建 router


router = APIRouter(prefix="/api/notification", tags=["notification"])


### 9.3 获取通知列表

@router.get("/list")
async def get_notification_list(
        page: int = Query(1, ge=1),
        page_size: int = Query(10, alias="pageSize", ge=1, le=100),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    rows, total = await notification.get_notification_list(db, user.id, page, page_size)
    has_more = total > page * page_size

    data = NotificationListResponse(
        list=[NotificationItemResponse.model_validate(item) for item in rows],
        total=total,
        has_more=has_more
    )

    return success_response(message="获取通知列表成功", data=data)

### 9.4 获取未读数量

@router.get("/unread-count")
async def get_unread_count(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    count = await notification.get_unread_count(db, user.id)
    data = NotificationUnreadCountResponse(unread_count=count)

    return success_response(message="获取未读数量成功", data=data)

### 9.5 标记单条已读

@router.put("/read/{notification_id}")
async def read_notification(
        notification_id: int,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    result = await notification.mark_notification_read(db, user.id, notification_id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="通知不存在")

    return success_response(message="标记已读成功")

### 9.6 全部标记已读

@router.put("/read-all")
async def read_all_notification(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    count = await notification.mark_all_notification_read(db, user.id)

    return success_response(message=f"全部标记已读成功，共更新{count}条通知")