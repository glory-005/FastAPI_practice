"""
FastAPI 应用入口。

职责：
1. 创建 FastAPI 实例；
2. 注册全局异常处理器（统一错误响应格式）；
3. 配置 CORS（允许前端开发服务器跨域调用后端）；
4. 挂载各业务模块的路由（news/users/favorite/history）。

本地启动方式（在 src 目录下）：
    uvicorn main:app --reload --port 8000
因为代码里用的是 `from routers import ...` 这种顶层包导入，
所以工作目录必须是 src/（或把 src 加入 PYTHONPATH）。
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from routers import news, users, favorite, history
from fastapi.middleware.cors import CORSMiddleware
from utils.exception_handlers import register_exception_handlers

from config.db_conf import engine
from config.cache_conf import redis_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理。

    启动时不需要做额外初始化（数据表由手工/迁移创建）；
    关闭时释放数据库连接池和 Redis 连接，避免进程退出时报
    “Event loop is closed”或在重载时泄漏连接。
    """
    yield
    await engine.dispose()
    await redis_client.aclose()


app = FastAPI(lifespan=lifespan)

# 注册全局异常处理器：HTTPException / IntegrityError / SQLAlchemyError / Exception
register_exception_handlers(app)

# 解决跨域问题
# 前端 Vite 开发服务器默认跑在 5173，后端在 8000，属于不同源，必须允许跨域。
# 说明：本项目认证用的是请求头里的 token，不依赖 Cookie，
# 因此 allow_credentials 设为 False，可以安全地配合 allow_origins=["*"]。
# 如果以后改成 Cookie 会话，必须把 ["*"] 换成明确的 origin 列表。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """
    健康检查/欢迎接口。

    Returns:
        dict: 固定返回 Hello World，可用于确认服务是否启动。
    """
    return {"message": "Hello World"}


# 注册路由：这里 include 的顺序不影响匹配，各 Router 的 prefix 不同
app.include_router(news.router)
app.include_router(users.router)
app.include_router(favorite.router)
app.include_router(history.router)

# 说明：项目没有在启动时自动建表（没有 lifespan 里的 create_all），
# 数据库表需要提前在 MySQL 中手工创建；如果要做自动化迁移，建议引入 Alembic。
