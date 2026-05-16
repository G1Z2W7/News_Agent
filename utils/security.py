from passlib.context import CryptContext

# bcrypt has a 72-byte limit on passwords; truncate to stay within bounds
_BCRYPT_MAX_LENGTH = 72

#创建密码上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_hash_password(password: str):
    return pwd_context.hash(password.encode()[:72].decode("utf-8", errors="replace"))

#密码验证:verify返回值为bool
def verify_password(plain_password, hashed_password):
    plain_password = plain_password.encode()[:72].decode("utf-8", errors="replace")
    return pwd_context.verify(plain_password, hashed_password)
