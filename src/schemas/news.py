"""
新闻相关的响应模型。

接口返回给前端的新闻数据分两种粒度：
- 列表项：NewsItemBase（不含正文），用于 /api/news/list、收藏列表、历史列表；
- 详情：NewsDetailResponse（含正文 + 相关新闻），用于 /api/news/detail。
"""

from typing import Optional

from pydantic import Field, ConfigDict, BaseModel

from schemas.base import NewsItemBase


class RelatedNewsResponse(BaseModel):
    """
    相关新闻响应（简化版，只包含必要字段）。

    相关新闻只需要“点进去”的信息，因此不返回正文，
    这样可以显著减小详情接口的响应体。
    """

    id: int
    title: str
    image: Optional[str] = None
    # 相关新闻按浏览量排序，前端会直接展示这个数字
    views: int

    model_config = ConfigDict(
        from_attributes=True,
    )


class NewsDetailResponse(NewsItemBase):
    """
    新闻详情响应：在 NewsItemBase 基础上新增 content 和 related_news。

    注意注释与代码的差异：这里继承的是 NewsItemBase，
    不是早期版本里的 NewsItemResponse。
    """

    content: str  # 新闻正文（列表接口不返回的字段）
    # default_factory=list 避免可变默认值被多个实例共享；别名 relatedNews 供前端使用
    related_news: list[RelatedNewsResponse] = Field(default_factory=list, alias="relatedNews")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )

    # 说明：crud/news.py 的 get_related_news 现在也只返回 id/title/image/views，
    # 与本模型的字段保持一致，避免前端在切换缓存实现时拿到不同字段。
