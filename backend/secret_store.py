"""Only system credential stores are accepted; never fall back to plaintext files."""

import os, re, stat, tempfile
from pathlib import Path
from backend.config import settings
import keyring
from keyring.errors import KeyringError

SERVICE = "app.datazone.model-api"


class SecretError(Exception):
    pass


def backend():
    store = keyring.get_keyring()
    module = type(store).__module__
    allowed = (
        "keyring.backends.macOS",
        "keyring.backends.Windows",
        "keyring.backends.SecretService",
        "keyring.backends.kwallet",
    )
    if not module.startswith(allowed):
        raise SecretError("系统凭据库不可用，密钥未保存；请先解锁系统钥匙串")
    return store


def cipher():
    from cryptography.fernet import Fernet

    path = Path(settings.master_key_file)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
        raise SecretError("主密钥必须为普通文件且仅当前用户可读（权限 600 或 400）")
    return Fernet(path.read_bytes().strip())


def encrypted_path(ref):
    if not re.fullmatch(r"[a-f0-9]{32,64}", ref):
        raise SecretError("凭据引用格式无效")
    folder = settings.data_dir / "encrypted-secrets"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder / ref


def encrypted_put(ref, key, codec=None):
    path = encrypted_path(ref)
    payload = (codec or cipher()).encrypt(key.encode())
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def put(ref, key):
    if settings.secret_backend == "encrypted":
        try:
            encrypted_put(ref, key)
            return
        except Exception as e:
            raise SecretError("无法加密保存凭据，请检查主密钥与数据目录") from e
    try:
        backend().set_password(SERVICE, ref, key)
    except (KeyringError, OSError) as e:
        raise SecretError("系统钥匙串拒绝保存，密钥未保存") from e


def get(ref):
    if not ref:
        return ""
    if settings.secret_backend == "encrypted":
        try:
            return cipher().decrypt(encrypted_path(ref).read_bytes()).decode()
        except Exception as e:
            raise SecretError("无法解密凭据，请检查主密钥及备份是否匹配") from e
    try:
        return backend().get_password(SERVICE, ref) or ""
    except (KeyringError, OSError) as e:
        raise SecretError("无法读取模型密钥，请解锁系统钥匙串") from e


def remove(ref):
    if not ref:
        return
    if settings.secret_backend == "encrypted":
        try:
            encrypted_path(ref).unlink(missing_ok=True)
            return
        except OSError as e:
            raise SecretError("无法移除加密凭据") from e
    try:
        backend().delete_password(SERVICE, ref)
    except keyring.errors.PasswordDeleteError:
        pass
    except (KeyringError, OSError) as e:
        raise SecretError("无法清理旧模型密钥，请检查系统钥匙串") from e
