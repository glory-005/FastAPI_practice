"""
浏览历史表 ORM 模型。

业务规则：
- 同一个用户对同一篇新闻只保留一条历史记录，重复浏览时只更新 view_time；
- 历史列表按 view_time 倒序展示；
- “只保留一条”的逻辑在 crud/history.py 中先查后写实现。
"""

from datetime import datetime

from sqlalchemy import Integer, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.users import User
from models.news import News


class History(Base):
    """浏览历史表 ORM 模型。"""

    __tablename__ = "history"

    # 创建索引
    __table_args__ = (
        # 同一用户 + 同一新闻只能有一条历史记录（数据库层兜底，防止并发插入重复）
        UniqueConstraint("user_id", "news_id", name="user_news_unique_history"),
        # 按用户查历史列表
        Index("fk_history_user_idx", "user_id"),
        # 按新闻查浏览记录
        Index("fk_history_news_idx", "news_id"),
        # 列表按浏览时间倒序，view_time 建索引可加速排序/分页
        Index("idx_view_time", "view_time"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="历史ID")
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey(User.id), nullable=False, comment="用户ID"
    )
    news_id: Mapped[int] = mapped_column(
        Integer, ForeignKey(News.id), nullable=False, comment="新闻ID"
    )
    # default=datetime.now 传的是函数本身，每次插入时才会调用，取到真实当前时间
    view_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False, comment="浏览时间"
    )

    def __repr__(self):
        return f"<History(id={self.id}, user_id={self.user_id}, news_id={self.news_id}, view_time={self.view_time})>"
