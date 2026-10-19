"""Bootstrap the local development environment without modifying global runtimes."""

from pathlib import Path
import secrets, subprocess, sys, json

root = Path(__file__).resolve().parent.parent
if not (root / ".env").exists():
    env = root / ".env"
    env.write_text(
        "\n".join(
            f"{key}={secrets.token_hex(24)}"
            for key in [
                "MYSQL_ROOT_PASSWORD",
                "MYSQL_PASSWORD",
                "NEO4J_PASSWORD",
                "SESSION_SECRET",
            ]
        )
        + "\n"
    )
    env.chmod(0o600)
subprocess.run([sys.executable, "-m", "venv", str(root / ".venv")], check=True)
subprocess.run(
    [str(root / ".venv/bin/pip"), "install", "-r", "backend/requirements.lock"],
    cwd=root,
    check=True,
)
subprocess.run(["npm", "ci"], cwd=root, check=True)
(root / "desktop/runtime.json").write_text(json.dumps({"projectRoot": str(root)}))
print("准备完成。启动 Docker Desktop 后运行 ./scripts/start.sh")
