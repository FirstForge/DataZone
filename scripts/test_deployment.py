"""Verify a disposable full deployment, restart and backup restore. Never uses user volumes."""

import os, secrets, subprocess, sys, time
from pathlib import Path
import httpx
from cryptography.fernet import Fernet


def main():
    ROOT = Path(__file__).resolve().parent.parent
    TEST = ROOT / ".runtime/deployment-test"
    TEST.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["COMPOSE_PROJECT_NAME"] = "datazone-deployment-tests"
    key = TEST / "master.key"
    if not key.exists():
        key.write_bytes(Fernet.generate_key())
    key.chmod(0o600)
    config = TEST / "server.env"
    values = dict(
        DATAZONE_PUBLIC_URL="http://localhost:18080",
        DATAZONE_SITE_ADDRESS="http://localhost",
        DATAZONE_HTTP_PORT="18080",
        DATAZONE_HTTPS_PORT="18443",
        DATAZONE_MASTER_KEY_PATH=str(key),
        MYSQL_ROOT_PASSWORD=secrets.token_hex(24),
        MYSQL_PASSWORD=secrets.token_hex(24),
        NEO4J_PASSWORD=secrets.token_hex(24),
    )
    config.write_text("\n".join(k + "=" + v for k, v in values.items()) + "\n")
    config.chmod(0o600)
    cmd = [
        "docker",
        "compose",
        "--env-file",
        str(config),
        "-f",
        str(ROOT / "infra/server/compose.yaml"),
    ]

    def run(parts, **kw):
        return subprocess.run(parts, cwd=ROOT, env=env, check=True, **kw)

    def compose(*parts, **kw):
        return run([*cmd, *parts], **kw)

    def ready():
        for _ in range(120):
            try:
                if (
                    httpx.get(
                        values["DATAZONE_PUBLIC_URL"] + "/api/health", timeout=3
                    ).status_code
                    == 200
                ):
                    return
            except httpx.HTTPError:
                pass
            time.sleep(1)
        raise RuntimeError("部署健康检查超时")

    def post(client, path, body):
        r = client.post("/api" + path, json=body)
        r.raise_for_status()
        return r.json()

    # Existing containers would mean the previous test did not clean up. Never overwrite their credentials.
    existing = compose("ps", "-aq", stdout=subprocess.PIPE, text=True).stdout.strip()
    if existing:
        raise RuntimeError("发现已有部署验收容器，请先确认并清理该独立测试项目")
    archive = TEST / "snapshot.backup.tar.gz"
    archive.unlink(missing_ok=True)
    try:
        compose("up", "-d", "--wait", "--wait-timeout", "240")
        ready()
        raw = compose(
            "exec",
            "-T",
            "api",
            "cat",
            "/data/setup-key",
            stdout=subprocess.PIPE,
            text=True,
        ).stdout.strip()
        with httpx.Client(
            base_url=values["DATAZONE_PUBLIC_URL"],
            headers={"Origin": values["DATAZONE_PUBLIC_URL"]},
            timeout=30,
        ) as c:
            password = "disposable-deployment-test-password"
            post(
                c,
                "/auth/setup",
                dict(
                    username="deployment-owner",
                    password=password,
                    name="Deployment owner",
                    team_name="Deployment team",
                    setup_key=raw,
                ),
            )
            boot = c.get("/api/bootstrap").json()
            space = next(x["id"] for x in boot["spaces"] if x["kind"] == "enterprise")
            lib = post(c, f"/spaces/{space}/libraries", {"name": "部署恢复验收"})["id"]
            doc = post(
                c,
                "/documents/text",
                dict(
                    library_id=lib, title="恢复证据", content="恢复星球｜围绕｜恢复恒星"
                ),
            )["id"]
            for _ in range(60):
                if c.get("/api/documents/" + doc).json()["status"] == "ready":
                    break
                time.sleep(0.5)
            else:
                raise RuntimeError("独立 worker 未完成资料处理")
            original = b"DataZone original file backup contract\n"
            uploaded = c.post(
                "/api/documents/file",
                data={"library_id": str(lib)},
                files={"file": ("original-proof.txt", original, "text/plain")},
            )
            uploaded.raise_for_status()
            original_id = uploaded.json()["id"]
            # Store a synthetic credential to prove encrypted files survive restore.
            post(
                c,
                f"/spaces/{space}/model-profiles",
                {
                    "config": {
                        "name": "备份凭据",
                        "base_url": "https://example.com",
                        "model": "unused-model",
                    },
                    "api_key": "synthetic-no-paid-provider-key",
                },
            )
            original_graph = c.get(f"/api/spaces/{space}/graph").json()
            assert original_graph["edges"]
            run(
                [
                    sys.executable,
                    "scripts/server.py",
                    "--env",
                    str(config),
                    "backup",
                    str(archive),
                ]
            )
            run(
                [
                    sys.executable,
                    "scripts/server.py",
                    "--env",
                    str(config),
                    "restore",
                    str(archive),
                    "--dry-run",
                ]
            )
            ready()
            extra = post(
                c, f"/spaces/{space}/libraries", {"name": "恢复后应消失的资料库"}
            )["id"]
            run(
                [
                    sys.executable,
                    "scripts/server.py",
                    "--env",
                    str(config),
                    "restore",
                    str(archive),
                    "--replace-existing",
                ]
            )
            ready()
            post(
                c, "/auth/login", {"username": "deployment-owner", "password": password}
            )
            overview = c.get(f"/api/spaces/{space}/overview").json()
            assert extra not in [x["id"] for x in overview["libraries"]]
            assert any(x["id"] == doc for x in overview["documents"])
            downloaded = c.get("/api/documents/" + original_id + "/download")
            downloaded.raise_for_status()
            assert downloaded.content == original
            assert (
                c.get(f"/api/spaces/{space}/graph").json()["edges"]
                == original_graph["edges"]
            )
            # Health after restart and a usable encrypted credential reference must both survive.
            saved = c.get(f"/api/spaces/{space}/model-settings").json()["profiles"]
            assert saved and saved[0]["has_key"]
            result = compose(
                "exec",
                "-T",
                "api",
                "python",
                "-c",
                "from backend.db import DB; from backend.model_config import ModelProfile; from backend.secret_store import get; from sqlalchemy import select; s=DB(); p=s.scalar(select(ModelProfile)); assert get(p.secret_ref)=='synthetic-no-paid-provider-key'; print('encrypted credential restored')",
                stdout=subprocess.PIPE,
                text=True,
            )
            assert "encrypted credential restored" in result.stdout
            compose("restart", "api", "worker")
            ready()
        print("完整部署、独立任务、重启、备份恢复、图谱及加密凭据恢复验收通过。")
    finally:
        compose("down", "-v")


if __name__ == "__main__":
    main()
