"""
全局异常处理的具体实现。

四个处理器共同遵守统一响应结构：

    {"code": <状态码>, "message": <提示语>, "data": <调试数据或 null>}

设计要点：
1. 业务异常（HTTPException）只返回状态码和 detail，不返回调试数据；
2. 数据库异常单独区分“完整性约束错误”（通常是用户输入问题，返回 400）
   和“其他数据库错误”（服务端问题，返回 500）；
3. DEBUG_MODE 打开时把异常类型、原始信息、traceback 放进 data，方便开发联调；
   上线前必须关闭，否则会把内部实现细节泄露给客户端。

注意：生产模式下还应把这些异常写入日志（logging / loguru），
目前只返回给前端，服务端没有留下任何记录。
"""

import os
import traceback

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette import status

# 开发模式：返回详细错误信息
# 生产模式：返回简化错误信息
# 通过环境变量控制：DEBUG_MODE=1 开启详细错误，0 关闭（生产环境应设为 0）
# 注意：bool("0") 为 True，所以不能用 os.getenv(...) 直接转 bool，要显式比较字符串。
DEBUG_MODE = os.getenv("DEBUG_MODE", "1").lower() in {"1", "true", "yes", "on"}


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """
    处理业务代码主动抛出的 HTTPException。

    Args:
        request: 当前请求（此处未使用，但 Starlette 处理器签名要求保留）。
        exc: 抛出的 HTTPException 实例，status_code 和 detail 来自 raise 时的参数。

    Returns:
        JSONResponse: code 与 HTTP 状态码一致，data 固定为 None。
    """
    # HTTPException 通常是业务逻辑主动抛出的（如 404 新闻不存在、401 未登录），data 保持 None
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "message": exc.detail,
            "data": None,
        },
    )


async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
    """
    处理数据库完整性约束错误（唯一索引冲突、外键不存在等）。

    Args:
        request: 当前请求，用于调试信息里记录 URL。
        exc: SQLAlchemy 的 IntegrityError，原始数据库错误在 exc.orig 中。

    Returns:
        JSONResponse: HTTP 400，提示语按约束类型做友好翻译。
    """
    error_msg = str(exc.orig)
    # 根据数据库返回的原始错误文本判断具体是哪种约束冲突
    # 说明：不同数据库（MySQL/PostgreSQL/SQLite）的错误文案不同，这里只做了 MySQL 的粗略匹配
    if "username_UNIQUE" in error_msg or "Duplicate-entry" in error_msg:
        detail = "用户名已存在"
    elif "FOREIGNKEY" in error_msg:
        detail = "关联数据不存在"
    else:
        detail = "数据约束冲突，请检查输入"

    # 开发模式下返回详细错误信息
    error_data = None
    if DEBUG_MODE:
        error_data = {
            "error_type": "IntegrityError",
            "error_detail": error_msg,
            "path": str(request.url),
        }

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "code": 400,
            "message": detail,
            "data": error_data,
        },
    )


async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """
    处理除完整性约束以外的其他数据库错误（连接断开、SQL 语法错误等）。

    Args:
        request: 当前请求。
        exc: SQLAlchemyError 实例。

    Returns:
        JSONResponse: HTTP 500，data 在开发模式下包含 traceback。
    """
    # 开发模式下返回详细错误信息
    error_data = None
    if DEBUG_MODE:
        error_data = {
            "error_type": type(exc).__name__,
            "error_detail": str(exc),
            # traceback.format_exc() 只能拿到“当前正在处理”的异常堆栈，
            # 在异常处理器里调用时通常还能拿到原始堆栈，但这依赖调用时机。
            "traceback": traceback.format_exc(),
            "path": str(request.url),
        }

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": 500,
            "message": "数据库操作失败，请稍后重试",
            "data": error_data,
        },
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    兜底处理器：捕获所有未被前面处理器匹配的异常。

    Args:
        request: 当前请求。
        exc: 任意 Exception 实例。

    Returns:
        JSONResponse: HTTP 500，开发模式下附带异常类型、信息和堆栈。

    注意：FastAPI/Starlette 仍会把异常交给 ServerErrorMiddleware 处理并重新抛出，
    因此即使这里返回了 JSON，控制台仍可能打印一次堆栈，这是正常的。
    """
    # 开发模式下返回详细错误信息
    error_data = None
    if DEBUG_MODE:
        error_data = {
            "error_type": type(exc).__name__,
            "error_detail": str(exc),
            # 格式化异常信息为字符串，方便日志记录和调试
            "traceback": traceback.format_exc(),
            "path": str(request.url),
        }

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": 500,
            "message": "服务器内部错误",
            "data": error_data,
        },
    )
