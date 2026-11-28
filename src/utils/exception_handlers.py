"""
全局异常处理器注册模块。

FastAPI 允许为不同异常类型注册处理器：
- HTTPException：业务代码主动抛出的 4xx/5xx；
- IntegrityError：数据库唯一约束、外键约束等完整性错误；
- SQLAlchemyError：其他数据库错误；
- Exception：兜底的所有未捕获异常。

注册顺序就是匹配优先级（其实 Starlette 会按异常类型的 MRO 精确匹配，
而非按注册顺序），因此 IntegrityError 必须先注册，
否则它会被更宽泛的 SQLAlchemyError 处理器“抢走”。
"""

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from utils.exception import (
    http_exception_handler,
    integrity_error_handler,
    sqlalchemy_error_handler,
    general_exception_handler,
)


def register_exception_handlers(app) -> None:
    """
    把所有全局异常处理器挂载到 FastAPI 应用上。

    Args:
        app: FastAPI 应用实例（在 src/main.py 中调用）。

    Returns:
        None
    """
    # 1. 业务异常：由路由函数 raise HTTPException 触发
    app.add_exception_handler(HTTPException, http_exception_handler)
    # 2. 数据库完整性错误：如用户名重复、外键不存在（必须放在 SQLAlchemyError 之前）
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    # 3. 其他数据库错误：连接失败、SQL 语法错误等
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)
    # 4. 兜底：所有未被上面捕获的异常，避免把 Python 堆栈直接暴露给客户端
    app.add_exception_handler(Exception, general_exception_handler)
