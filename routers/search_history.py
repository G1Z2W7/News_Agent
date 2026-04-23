from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from config.db_conf import get_db
from crud import search_history
from models.search_history import SearchHistory
from models.users import User
from schemas.search_history import SearchHistoryItemResponse, SearchHistoryListResponse, AddSearchHistory
from utils.auth import get_current_user
from utils.response import success_response

router = APIRouter(prefix="/hd-api-doc/search", tags=["search"])


@router.get("/search_history")
async def get_search_history(
        limit: int = 10,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
):
    rows = await search_history.get_search_history(db, user.id, limit)
    data = SearchHistoryListResponse(
        list=[
            SearchHistoryItemResponse.model_validate(item)
            for item in rows
        ]
    )

    return success_response(message="获取成功",data=data)


@router.post("/add_search_history")
async def add_search_history(
        data: AddSearchHistory,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    result = await search_history.create_search_history(db, user.id,data.keyword)

    if result is None:
        return success_response(message="关键词长度不足，未保存搜索历史")

    return success_response(
        message="保存搜索历史成功",
        data=SearchHistoryItemResponse.model_validate(result)
    )


@router.delete("/add_one_history/{history_id}")
async def delete_search_history(
        history_id: int,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    result = await search_history.delete_search_history(db, user.id, history_id)

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="搜索历史不存在"
        )

    return success_response(message="删除搜索历史成功")


@router.delete("/clear_search_history")
async def clear_search_history(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    count = await search_history.delete_all_search_history(db, user.id)

    return success_response(message=f"清空搜索历史成功，共删除{count}条记录")
