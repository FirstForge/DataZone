"""Restore refuses corrupt or unsafe snapshots before touching a running instance."""

import argparse, hashlib, io, json, tarfile
from pathlib import Path
import pytest
from scripts import server


def snapshot(tmp, *, broken_hash=False, traversal=False):
    key = tmp / "master.key"
    key.write_bytes(b"synthetic-test-master-key")
    key.chmod(0o600)
    env = tmp / "server.env"
    env.write_text("DATAZONE_MASTER_KEY_PATH=" + str(key) + "\n")

    def nested(name):
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w") as tar:
            info = tarfile.TarInfo("../escape" if traversal else name)
            data = b"content"
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        return out.getvalue()

    files = {
        "mysql.sql": b"-- snapshot",
        "app-data.tar": nested("uploads/doc"),
        "graph-data.tar": nested("databases/neo4j/store"),
        "server.env": env.read_bytes(),
    }
    manifest = {
        "format": 1,
        "master_key_sha256": hashlib.sha256(key.read_bytes()).hexdigest(),
        "sha256": {
            name: hashlib.sha256(data).hexdigest() for name, data in files.items()
        },
    }
    if broken_hash:
        manifest["sha256"]["mysql.sql"] = "bad"
    files["manifest.json"] = json.dumps(manifest).encode()
    path = tmp / "snapshot.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return argparse.Namespace(path=path, env=env, dry_run=True, replace_existing=False)


def test_valid_restore_dry_run_never_calls_docker(tmp_path, monkeypatch):
    args = snapshot(tmp_path)
    monkeypatch.setattr(
        server, "compose", lambda *a, **kw: pytest.fail("dry-run must not call Docker")
    )
    server.restore(args)


@pytest.mark.parametrize("kind", ["corrupt", "wrong-key", "unsafe-path"])
def test_invalid_backup_fails_before_stopping_services(tmp_path, monkeypatch, kind):
    args = snapshot(
        tmp_path, broken_hash=kind == "corrupt", traversal=kind == "unsafe-path"
    )
    if kind == "wrong-key":
        (tmp_path / "master.key").write_bytes(b"different-key")
    monkeypatch.setattr(
        server,
        "compose",
        lambda *a, **kw: pytest.fail("invalid backup must not call Docker"),
    )
    with pytest.raises(RuntimeError):
        server.restore(args)
