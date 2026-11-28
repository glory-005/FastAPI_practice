"""
新闻与新闻分类的 ORM 模型。

表结构：
- news_category：新闻分类（头条、社会、科技……），表名是单数，与现有数据库保持一致
- news：新闻正文，通过 category_id 关联分类

两个表都继承 models/base.py 里的 Base（统一 MetaData）和 TimestampMixin
（自动获得 created_at / updated_at 两列）。
"""

from typing import Optional
from datetime import datetime

from sqlalchemy import Integer, DateTime, String, Index, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, TimestampMixin


class Category(TimestampMixin, Base):
    """新闻分类表。"""

    __tablename__ = "news_category"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="分类ID")
    # unique=True 由数据库保证分类名不重复
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False, comment="分类名称")
    # 前端按这个字段升序展示分类，数字越小越靠前
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="排序顺序")

    def __repr__(self):
        # 调试时打印对象能看到关键字段，而不是一串内存地址
        return f"<Category(id={self.id}, name={self.name}, sort_order={self.sort_order})>"


class News(TimestampMixin, Base):
    """新闻表。"""

    __tablename__ = "news"

    __table_args__ = (
        # category_id 上的普通索引：按分类分页查询新闻时使用
        Index("fk_news_category_idx", "category_id"),
        # publish_time 上的普通索引：按发布时间排序/筛选时使用
        Index("idx_publish_time", "publish_time"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="新闻ID")
    title: Mapped[str] = mapped_column(String(255), nullable=False, comment="新闻标题")
    # description/image/author 允许为空（Optional[...] 在 SQLAlchemy 2.0 中推导为 nullable=True）
    description: Mapped[Optional[str]] = mapped_column(String(500), comment="新闻简介")
    # 正文可能很长，用 Text 而不是 VARCHAR
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="新闻内容")
    image: Mapped[Optional[str]] = mapped_column(String(255), comment="封面图片")
    author: Mapped[Optional[str]] = mapped_column(String(50), comment="作者")
    # 外键指向 news_category.id；这里用字符串表名，避免类定义顺序问题
    category_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("news_category.id"), nullable=False, comment="分类ID"
    )
    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="浏览次数")
    publish_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, comment="发布时间"
    )

    def __repr__(self):
        return f"<News(id={self.id}, title={self.title},views={self.views})>"
