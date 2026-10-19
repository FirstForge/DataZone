"""Only system credential stores are accepted; never fall back to plaintext files."""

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


def put(ref, key):
    try:
        backend().set_password(SERVICE, ref, key)
    except (KeyringError, OSError) as e:
        raise SecretError("系统钥匙串拒绝保存，密钥未保存") from e


def get(ref):
    if not ref:
        return ""
    try:
        return backend().get_password(SERVICE, ref) or ""
    except (KeyringError, OSError) as e:
        raise SecretError("无法读取模型密钥，请解锁系统钥匙串") from e


def remove(ref):
    if not ref:
        return
    try:
        backend().delete_password(SERVICE, ref)
    except keyring.errors.PasswordDeleteError:
        pass
    except (KeyringError, OSError) as e:
        raise SecretError("无法清理旧模型密钥，请检查系统钥匙串") from e
