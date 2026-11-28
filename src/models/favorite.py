"""
收藏表 ORM 模型。

业务规则：一个用户对同一篇新闻只能收藏一次；
再次收藏由 CRUD 做幂等处理，数据库唯一约束作为最后防线。
"""

from datetime import datetime

from sqlalchemy import UniqueConstraint, Index, Integer, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.news import News
from models.users import User


class Favorite(Base):
    """收藏表 ORM 模型。"""

    __tablename__ = "favorite"

    # __table_args__ 里可以放表级约束和索引
    __table_args__ = (
        # 唯一约束：同一用户 + 同一新闻只能有一条记录（数据库层的最后一道防线）
        UniqueConstraint("user_id", "news_id", name="user_news_unique"),
        # 两个外键列分别建索引：按用户查收藏列表、按新闻统计收藏数时会用到
        Index("fk_favorite_user_idx", "user_id"),
        Index("fk_favorite_news_idx", "news_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="收藏ID")
    # ForeignKey(User.id) 直接引用 User 类，比写字符串表名更直观
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey(User.id), nullable=False, comment="用户ID"
    )
    news_id: Mapped[int] = mapped_column(
        Integer, ForeignKey(News.id), nullable=False, comment="新闻ID"
    )
    # 与项目其他模型统一使用本地时间 datetime.now（原来是 utcnow，会差 8 小时）
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False, comment="收藏时间"
    )

    def __repr__(self):
        return f"<Favorite(id={self.id}, user_id={self.user_id}, news_id={self.news_id}, created_at={self.created_at})>"
