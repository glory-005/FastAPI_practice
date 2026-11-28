"""
响应/请求模型的公共基类。

命名约定（与前端字段对齐）：
- Python/数据库内部统一用 snake_case（如 category_id、publish_time）；
- 返回给前端时通过 alias 转成 camelCase（如 categoryId、publishTime）；
- populate_by_name=True 允许后端用 snake_case 字段名构造模型，
  这样 NewsItemBase.model_validate(ORM 对象) 才能直接按属性名取到值。

注意：本文件只有“新闻列表项”的公共字段，新闻正文、相关新闻等
更细的响应结构在 schemas/news.py 中扩展。
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class NewsItemBase(BaseModel):
    """
    新闻列表项 / 收藏项 / 历史项共用的基础字段。

    字段与数据库 news 表对应，但刻意不包含 content（正文），
    因为列表接口数据量大，只返回摘要字段即可。
    """

    id: int
    title: str
    description: Optional[str] = None
    image: Optional[str] = None
    author: Optional[str] = None
    # 使用别名 categoryId 输出给前端；populate_by_name=True 时也可用 category_id 赋值
    category_id: int = Field(alias="categoryId")
    views: int
    # 发布时间可能为空（历史数据），别名 publishTime 与前端/接口文档一致
    publish_time: Optional[datetime] = Field(None, alias="publishTime")

    model_config = ConfigDict(
        # 允许把 ORM 对象直接传进 model_validate()
        from_attributes=True,
        # 允许按字段名（而非别名）赋值/校验
        populate_by_name=True,
    )
