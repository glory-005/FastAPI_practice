"""
所有 ORM 模型共用的声明式基类。

为什么需要它：
SQLAlchemy 的每个 DeclarativeBase 都自带一份独立的 MetaData。
如果每个模型文件各写一个 Base，各表就会分散在不同的 MetaData 里，
导致 Base.metadata.create_all() 只能看到其中一部分表，
跨文件的 ForeignKey 也必须依赖“谁先被导入”才能解析。

约定：
- 所有模型统一继承这里的 Base；
- 需要 created_at / updated_at 的表再额外继承 TimestampMixin。
"""

from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """全局唯一的声明式基类，所有 ORM 模型都继承它。"""


class TimestampMixin:
    """
    为表补充创建时间、更新时间两列。

    用法：
        class Article(TimestampMixin, Base):
            ...
    注意 MRO 顺序：Mixin 要写在 Base 前面，列才会被正确收集。
    """

    # default 接收“函数对象”而不是函数调用结果：
    # 每次 INSERT 时 SQLAlchemy 才会调用 datetime.now()，保证每条记录时间不同
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        comment="创建时间",
    )
    # onupdate：每次 UPDATE 时自动刷新该列
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
        comment="更新时间",
    )
