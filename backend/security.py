"""Password and browser session policy."""
import hashlib, re
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import HTTPException

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash('not-a-real-account-password')
COOKIE = 'datazone_session'
SESSION_SECONDS = 7 * 24 * 60 * 60

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def username(value):
    value = value.strip().lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,63}', value):
        raise HTTPException(422, '用户名为 3–64 位英文字母、数字、点、下划线或短横线')
    return value

def password(value):
    if not 12 <= len(value) <= 128:
        raise HTTPException(422, '密码长度须为 12–128 个字符')
    return hasher.hash(value)

def verify(encoded, plain):
    try:
        return hasher.verify(encoded or DUMMY_HASH, plain)
    except (VerificationError, InvalidHashError):
        return False
