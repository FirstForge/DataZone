"""Credentials remain encrypted at rest and fail closed on a mismatched key."""

import dataclasses
import pytest
from cryptography.fernet import Fernet
from backend import secret_store


def test_encrypted_roundtrip_and_wrong_key(tmp_path, monkeypatch):
    key = tmp_path / "master"
    key.write_bytes(Fernet.generate_key())
    key.chmod(0o600)
    config = dataclasses.replace(
        secret_store.settings,
        data_dir=tmp_path,
        secret_backend="encrypted",
        master_key_file=str(key),
    )
    monkeypatch.setattr(secret_store, "settings", config)
    ref = "a" * 32
    secret = "synthetic-contract-secret"
    secret_store.put(ref, secret)
    assert secret_store.get(ref) == secret
    assert secret.encode() not in (tmp_path / "encrypted-secrets" / ref).read_bytes()
    key.write_bytes(Fernet.generate_key())
    with pytest.raises(secret_store.SecretError):
        secret_store.get(ref)
    secret_store.remove(ref)
    assert not (tmp_path / "encrypted-secrets" / ref).exists()


def test_key_permissions_and_path_traversal(tmp_path, monkeypatch):
    key = tmp_path / "master"
    key.write_bytes(Fernet.generate_key())
    key.chmod(0o644)
    monkeypatch.setattr(
        secret_store,
        "settings",
        dataclasses.replace(
            secret_store.settings,
            data_dir=tmp_path,
            secret_backend="encrypted",
            master_key_file=str(key),
        ),
    )
    with pytest.raises(secret_store.SecretError):
        secret_store.put("b" * 32, "secret")
    with pytest.raises(secret_store.SecretError):
        secret_store.put("../escape", "secret")
