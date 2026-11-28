"""
浏览历史相关的请求/响应模型。

对应接口：
- POST   /api/history/add  -> HistoryAddResponse
- GET    /api/history/list -> HistoryListResponse
- DELETE /api/history/delete/{history_id}、/clear -> 只返回 message
"""

from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict

from schemas.base import NewsItemBase


class HistoryAddRequest(BaseModel):
    """添加历史记录请求。"""

    # 前端传 JSON：{"newsId": 1}；别名让 Pydantic 能接收驼峰字段
    news_id: int = Field(..., alias="newsId")


class HistoryAddResponse(BaseModel):
    """添加历史记录成功的响应，字段与 API 文档保持一致。"""

    id: int
    user_id: int = Field(..., alias="userId")
    news_id: int = Field(..., alias="newsId")
    view_time: datetime = Field(..., alias="viewTime")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )


class HistoryNewsItemResponse(NewsItemBase):
    """
    浏览历史列表中的新闻项响应。

    新闻摘要字段来自 News 表，historyId / viewTime 来自 history 表，
    crud.history.get_history_list 通过 JOIN 一次查出两者。
    """

    history_id: int = Field(alias="historyId")
    view_time: datetime = Field(alias="viewTime")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )


class HistoryListResponse(BaseModel):
    """分页历史列表。"""

    list: list[HistoryNewsItemResponse]
    total: int
    has_more: bool = Field(alias="hasMore")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )
