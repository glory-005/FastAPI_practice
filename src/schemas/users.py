"""
用户相关的请求/响应模型。

分为：
- UserRequest：注册、登录的请求体（username + password）；
- UserInfoBase / UserInfoResponse：用户公开信息的返回结构；
- UserAuthResponse：登录/注册成功后的返回结构（token + userInfo）；
- UserUpdateRequest：更新个人资料的请求体；
- PasswordUpdateRequest：修改密码的请求体。

所有这些模型都不包含 password 字段，确保密码哈希不会随着用户信息接口泄露出去。
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional


class UserRequest(BaseModel):
    """注册/登录请求体。"""

    # 说明：这里保留最小校验，避免影响已注册的短密码用户；
    # 新项目建议增加 min_length=3 / max_length=50 等约束。
    username: str
    password: str


class UserInfoBase(BaseModel):
    """用户可修改的公开资料字段（更新接口复用）。"""

    nickname: Optional[str] = Field(None, max_length=50, description="昵称")
    avatar: Optional[str] = Field(None, max_length=200, description="头像")
    # 说明：数据库 gender 是 Enum('male','female','unknown')，
    # 若需要更早地拦截非法值，可改成 Literal["male", "female", "unknown"]。
    gender: Optional[str] = Field(None, max_length=10, description="性别")
    bio: Optional[str] = Field(None, max_length=500, description="简介")


class UserInfoResponse(UserInfoBase):
    """返回给前端的用户信息。"""

    id: int = Field(..., description="用户ID")
    username: str = Field(..., description="用户名")

    model_config = ConfigDict(
        from_attributes=True,  # 从 ORM 对象属性中获取数据
    )


class UserAuthResponse(BaseModel):
    """登录/注册成功的响应：token + 用户信息。"""

    # 注意：这里必须是字符串。路由层要传 token.token，
    # 不能把 UserToken ORM 对象直接传进来（Pydantic 不会把对象强转成 str）。
    token: str
    user_info: UserInfoResponse = Field(..., alias="userInfo")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )


class UserUpdateRequest(BaseModel):
    """更新个人资料的请求体（所有字段可选，只更新传了的字段）。"""

    nickname: Optional[str] = Field(None, max_length=50, description="昵称")
    avatar: Optional[str] = Field(None, max_length=200, description="头像")
    gender: Optional[str] = Field(None, max_length=10, description="性别")
    bio: Optional[str] = Field(None, max_length=500, description="简介")
    phone: Optional[str] = Field(None, max_length=11, description="手机号")


class PasswordUpdateRequest(BaseModel):
    """修改密码的请求体。

    前端发送的是驼峰字段：
        {"oldPassword": "...", "newPassword": "..."}
    因此用 alias 接收，并开启 populate_by_name，后端也可以按 snake_case 赋值。
    """

    old_password: str = Field(..., alias="oldPassword", min_length=1, max_length=72, description="当前密码")
    new_password: str = Field(..., alias="newPassword", min_length=6, max_length=72, description="新密码")

    model_config = ConfigDict(
        populate_by_name=True,
    )
