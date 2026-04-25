from fastapi import APIRouter, Query, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from config.db_conf import get_db
from crud import comment, notification
from models.users import User
from schemas.comment import CommentItemResponse, CommentListResponse, CommentAddRequest
from utils.auth import get_current_user
from utils.response import success_response

router=APIRouter(prefix="/api/comment", tags=["comment"])


def build_comment_item(row, reply_count: int = 0, replies: list | None
= None):
    comment_obj, username, nickname, avatar = row

    return CommentItemResponse(
        **comment_obj.__dict__,
        username=username,
        nickname=nickname,
        avatar=avatar,
        reply_count=reply_count,
        replies=replies or []
    )


#获取评论列表
@router.get("/list")
async def get_comment_list(
        news_id:int=Query(...,alias="newsId"),
        page:int=Query(1,ge=1),
        page_size:int=Query(10,ge=1,le=100,alias="pageSize"),
        db:AsyncSession = Depends(get_db)
):
    offset = (page-1)*page_size
    rows,total=await comment.get_comment_list(db, news_id, offset, page_size)

    root_ids = [comment_obj.id for comment_obj, _, _, _ in rows]

    reply_map = await comment.get_reply_map_by_root_ids(db, root_ids)

    comment_list = []

    for row in rows:
        comment_obj, _, _, _ = row
        reply_rows = reply_map.get(comment_obj.id, [])

        replies = [
            build_comment_item(reply_row, reply_count=0, replies=[])
            for reply_row in reply_rows
        ]

        item = build_comment_item(
            row,
            reply_count=len(replies),
            replies=replies
        )
        comment_list.append(item)

    has_more=total>page*page_size
    data=CommentListResponse(
        list=comment_list,
        total=total,
        has_more=has_more
    )
    return success_response(message="获取评论列表成功",data=data)


#获取回复列表
@router.get("/replies")
async def get_reply_list(
        comment_id:int=Query(...,alias="commentId"),
        page:int=Query(1,ge=1),
        page_size:int=Query(10,ge=1,le=100,alias="pageSize"),
        db:AsyncSession = Depends(get_db)
):
    offset = (page-1)*page_size
    rows,total=await comment.get_comment_reply_list(db, comment_id, offset, page_size)

    reply_list = [build_comment_item(row, reply_count=0, replies=[]) for
                  row in rows]
    has_more=total>page*page_size
    data=CommentListResponse(
        list=reply_list,
        total=total,
        has_more=has_more
    )
    return success_response(message="获取回复列表成功",data=data)


@router.post("/add")
async def add_comment(
        comment_data:CommentAddRequest,
        db:AsyncSession = Depends(get_db),
        user:User=Depends(get_current_user)
    ):
    # 如果是回复评论，先查出父评论，后面用于通知被回复用户
    parent_comment = None
    if comment_data.parent_id is not None:
        parent_comment = await comment.get_comments_by_id(db,comment_data.parent_id)
    result=await comment.create_comment(
        db,
        user.id,
        comment_data.news_id,
        comment_data.content,
        comment_data.parent_id
    )


    if not result:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="添加失败")

    # 一级评论：通知新闻发布者
    if parent_comment is None:
        await notification.create_comment_news_notification(
            db=db,
            sender_user=user,
            news_id=result.news_id,
            comment_id=result.id,
            content=result.content
        )
        # 回复评论：通知被回复评论的作者
    else:
        await notification.create_reply_comment_notification(
            db=db,
            sender_user=user,
            parent_comment=parent_comment,
            new_comment=result,
            content=result.content
        )
    response_data=CommentItemResponse(
        **result.__dict__,
        username=user.username,
        nickname=user.nickname,
        avatar=user.avatar,
        reply_count=0
    )
    return success_response(message="添加成功",data=response_data)

#删除评论

@router.delete("/delete/{comment_id}")
async def delete_comment(
        comment_id:int,
        db:AsyncSession = Depends(get_db),
        user:User=Depends(get_current_user)
    ):
    result=await comment.delete_comment(db, comment_id,user.id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="评论不存在")

    return success_response(message="删除成功")
