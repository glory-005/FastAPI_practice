"""
用户与用户令牌的 ORM 模型。

表结构：
- user：账号信息（用户名、密码哈希、昵称、头像、性别、简介、手机号）
- user_token：登录令牌（UUID），一个用户对应一条记录，重新登录会覆盖旧 token

认证方案说明：
本项目没有使用 JWT，而是把随机 UUID 存到 user_token 表里，
请求时用 Authorization 头携带 token 反查用户（见 utils/auth.py）。
优点是实现简单、可以随时让 token 失效；缺点是每次请求都要查一次数据库。

两个模型都继承 models/base.py 中的统一 Base。
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import Index, Integer, String, Enum, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class User(Base):
    """用户信息表 ORM 模型。"""

    __tablename__ = "user"

    __table_args__ = (
        # username 字段本身已经 unique=True，会生成唯一约束；
        # 这里再建一个普通（非 unique）索引，名字虽然叫 username_UNIQUE，但语义重复。
        Index("username_UNIQUE", "username"),
        Index("phone_UNIQUE", "phone"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="用户ID")
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, comment="用户名")
    # 只存 bcrypt 哈希，不存明文；长度 255 足够容纳 $2b$ 开头的 bcrypt 字符串
    password: Mapped[str] = mapped_column(String(255), nullable=False, comment="密码（加密存储）")
    nickname: Mapped[Optional[str]] = mapped_column(String(50), comment="昵称")
    avatar: Mapped[Optional[str]] = mapped_column(
        String(255),
        comment="头像URL",
        default="https://fastly.jsdelivr.net/npm/@vant/assets/cat.jpeg",
    )

    # Enum 把数据库层的取值限制在 male/female/unknown 三种
    gender: Mapped[Optional[str]] = mapped_column(
        Enum("male", "female", "unknown"), comment="性别", default="unknown"
    )
    bio: Mapped[Optional[str]] = mapped_column(
        String(500), comment="个人简介", default="这个人很懒，什么都没留下"
    )
    phone: Mapped[Optional[str]] = mapped_column(String(20), unique=True, comment="手机号")

    # 注意：default 必须传“函数对象”datetime.now，不能写成 datetime.now()。
    # 写成 datetime.now() 会在模块导入时只执行一次，所有用户拿到同一个时间。
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间"
    )

    def __repr__(self):
        return f"<User(id={self.id},username='{self.username}',nickname='{self.nickname}')>"


class UserToken(Base):
    """用户令牌表 ORM 模型。"""

    __tablename__ = "user_token"

    __table_args__ = (
        # token 必须全局唯一；user_id 建索引用于“按用户查 token”/登录时覆盖旧 token
        Index("token_UNIQUE", "token"),
        Index("fk_user_token_user_idx", "user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="令牌ID")
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey(User.id), nullable=False, comment="用户ID"
    )
    # 用 uuid4 生成的字符串，难以被猜测
    token: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, comment="令牌值")
    # 过期时间：登录时写为“当前时间 + 7 天”，校验时与当前时间比较（见 crud/users.py）
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="过期时间")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, comment="创建时间"
    )

    def __repr__(self):
        return f"<UserToken(id={self.id},user_id={self.user_id},token='{self.token}')>"
