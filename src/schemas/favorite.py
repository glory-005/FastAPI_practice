"""
收藏相关的请求/响应模型。

对应接口：
- GET  /api/favorite/check  -> FavoriteCheckResponse
- POST /api/favorite/add    -> FavoriteAddResponse
- GET  /api/favorite/list   -> FavoriteListResponse
- DELETE /api/favorite/remove、/clear -> 只返回 message
"""

from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict

from schemas.base import NewsItemBase


class FavoriteCheckResponse(BaseModel):
    """收藏状态检查结果。"""

    # 别名 isFavorite 供前端使用；路由里用 FavoriteCheckResponse(isFavorite=...) 按别名赋值
    is_favorite: bool = Field(..., alias="isFavorite")


class FavoriteAddResponse(BaseModel):
    """添加收藏成功的响应，字段与 API 文档保持一致。"""

    id: int
    user_id: int = Field(..., alias="userId")
    news_id: int = Field(..., alias="newsId")
    create_time: datetime = Field(..., alias="createTime")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )


class FavoriteNewsItemResponse(NewsItemBase):
    """
    收藏列表中的一条记录：新闻摘要 + 收藏记录本身的字段。

    继承 NewsItemBase 后自动带 id/title/description/image/author/categoryId/views/publishTime。
    """

    favorite_id: int = Field(alias="favoriteId")
    favorite_time: datetime = Field(alias="favoriteTime")

    # 注意：父类 NewsItemBase 已经定义了 model_config，
    # 子类重新声明会覆盖父类配置，所以这里必须把 from_attributes 和 populate_by_name 再写一遍。
    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )


class FavoriteAddRequest(BaseModel):
    """添加收藏的请求体。

    前端发送的是 JSON 请求体：
        {"newsId": 1}
    """

    news_id: int = Field(..., alias="newsId")


class FavoriteListResponse(BaseModel):
    """分页收藏列表。"""

    list: list[FavoriteNewsItemResponse]
    total: int
    has_more: bool = Field(..., alias="hasMore")

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )
