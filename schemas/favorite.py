from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict

from schemas.base import NewsItemBase


class FavoriteCheckResponse(BaseModel):
    is_favorite: bool = Field(..., alias="isFavorite")


class FavoriteAddRequest(BaseModel):
    news_id: int = Field(..., alias="newsId")






 #规划两个类：一个新闻模型类+收藏类
 #新闻模型类（base.NewsItemBase)
class FavoriteAddResponse(NewsItemBase):
    favorite_id: int = Field(..., alias="favoriteId")
    favorite_time: datetime = Field(..., alias="favoriteTime")
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


#收藏列表接口响应模型类

class FavoriteListResponse(BaseModel):
    list : list[FavoriteAddResponse]
    total: int
    has_more: bool = Field(..., alias="hasMore")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )
