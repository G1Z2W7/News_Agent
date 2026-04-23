from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AddSearchHistory(BaseModel):
    keyword: str = Field(..., alias="keyword")


class SearchHistoryItemResponse(BaseModel):
    id: int
    keyword: str
    search_count: int = Field(..., alias="searchCount")
    last_search_time: datetime = Field(...,
                                       alias="lastSearchTime")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


class SearchHistoryListResponse(BaseModel):
    list: list[SearchHistoryItemResponse]
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )

