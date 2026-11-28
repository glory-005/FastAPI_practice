"""
统一成功响应封装。

项目中所有接口的响应体都约定为三段式：

    {
        "code": 200,        # 业务状态码（与 HTTP 状态码保持一致）
        "message": "success",  # 给用户看的提示语
        "data": {}          # 真正的业务数据，没有数据时为 null
    }

把这段结构集中到 success_response()，可以保证各接口返回格式一致，
前端（frontend/src/store/*）也只需要判断 res.data.code === 200。

注意：这里返回的是 JSONResponse，HTTP 状态码固定为 200；
业务失败（404/401 等）由异常处理器在 utils/exception.py 中统一构造错误响应。
"""

from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder


def success_response(message: str = "success", data=None) -> JSONResponse:
    """
    构造统一格式的成功响应。

    Args:
        message: 提示信息，默认 "success"。
        data: 业务数据，可以是 Pydantic 模型、ORM 对象、dict、list 等；
              交给 jsonable_encoder 做 JSON 序列化（自动处理 datetime、模型等类型）。

    Returns:
        JSONResponse: HTTP 200 + {code, message, data} 结构。
    """
    content = {
        "code": 200,
        "message": message,
        "data": data,
    }
    # jsonable_encoder 会递归地把不可直接 JSON 化的对象（datetime、BaseModel 等）转成基础类型
    return JSONResponse(content=jsonable_encoder(content))
