"""
数据库配置模块。

使用 SQLAlchemy 2.x 的异步 API：
- create_async_engine：创建异步引擎（驱动为 aiomysql）；
- async_sessionmaker：创建“会话工厂”，每次请求从工厂里取一个 AsyncSession；
- get_db：FastAPI 依赖项，负责会话的创建、提交/回滚和关闭。

调用链示例：
    GET /api/news/list
        -> Depends(get_db) 创建 session
        -> 路由函数把 session 传给 crud 函数执行 SQL
        -> 请求结束后 get_db 统一 commit（或异常时 rollback）并 close
"""

import os

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession

# 数据库连接 URL
# 格式：mysql+aiomysql://用户名:密码@主机:端口/数据库名?charset=utf8mb4
# 默认值仅用于本地开发；部署时通过环境变量 DATABASE_URL 覆盖，
# 避免把生产库账号密码写进源码/版本库。
SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+aiomysql://root:MySql123@localhost:3306/news_app?charset=utf8mb4",
)

# 创建异步数据库引擎（全局单例，整个应用共用连接池）
engine = create_async_engine(
    SQLALCHEMY_DATABASE_URL,
    # 打印每条 SQL，便于学习/调试；生产环境应通过环境变量关闭（如 SQL_ECHO=0）
    echo=os.getenv("SQL_ECHO", "1") == "1",
    pool_size=10,  # 连接池常驻连接数
    max_overflow=20,  # 高峰期允许额外创建的连接数（最大 10 + 20 = 30）
)

# 创建异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    # 提交后不让 ORM 对象过期：否则 commit 之后再访问 user.username 会触发懒加载，
    # 而异步会话中懒加载会报 MissingGreenlet 错误
    expire_on_commit=False,
)


async def get_db():
    """
    FastAPI 依赖项：为一次请求提供一个数据库会话。

    生成器依赖的执行顺序：
    1. 请求进入路由前：创建 session 并 yield 给路由函数；
    2. 路由正常返回后：执行 yield 之后的代码 -> commit；
    3. 路由抛异常时：except 分支 -> rollback，再把异常继续抛给全局异常处理器；
    4. 无论成功失败：finally 中关闭会话，把连接还给连接池。

    Yields:
        AsyncSession: 当前请求独享的数据库会话。

    注意：
    - 这里“自动 commit”意味着路由/crud 里通常不需要再手动 commit，
      但当前项目里两者都写了，属于重复提交（幂等、无害，但语义上应统一）；
    - rollback 只覆盖请求处理阶段，异常处理器里再做数据库写操作要另开会话。
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session  # 把会话交给路由函数使用
            await session.commit()  # 路由正常结束，提交本请求内所有未提交的变更
        except Exception as e:
            await session.rollback()  # 出现任何异常都回滚，避免脏数据
            raise e  # 重新抛出，交给 utils/exception.py 里的全局异常处理器
        finally:
            await session.close()  # 显式关闭（async with 退出时也会关，这里写得冗余但清晰）
