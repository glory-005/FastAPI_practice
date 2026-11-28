"""
密码安全工具模块。

职责：把“明文密码 -> 哈希”和“明文密码 + 哈希 -> 是否匹配”这两件事收口到一处，
避免在 crud、router 等业务代码里散落加密细节。

安全约定：
1. 数据库 user 表的 password 字段只保存 bcrypt 哈希值，绝不保存明文；
2. 哈希结果本身带随机盐，所以同一个密码每次 hash() 的结果都不同，这是正常现象；
3. bcrypt 只处理前 72 字节，超长密码会被截断，必要时应在 Schema 层限制密码长度。
"""

from passlib.context import CryptContext

# CryptContext 是 passlib 的密码算法上下文对象：
# - schemes=["bcrypt"]：指定使用 bcrypt 算法；
# - deprecated="auto"：把非首选算法自动标记为“已过时”，
#   以后要升级算法时可以让旧哈希继续校验通过，并在用户下次登录时重新哈希。
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_hash_password(password: str) -> str:
    """
    生成密码哈希（注册、修改密码时使用）。

    Args:
        password: 用户提交的明文密码。

    Returns:
        str: bcrypt 哈希字符串（形如 $2b$12$...，包含算法标识、盐和摘要）。
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    校验明文密码是否与数据库中的哈希匹配（登录时使用）。

    Args:
        plain_password: 用户本次输入的明文密码。
        hashed_password: 数据库中保存的哈希值。

    Returns:
        bool: 匹配返回 True，不匹配返回 False。

    说明：verify() 会从 hashed_password 中解析出盐和算法参数，
    再用同样的参数重新计算摘要做比较，因此不需要额外保存盐。
    """
    return pwd_context.verify(plain_password, hashed_password)
