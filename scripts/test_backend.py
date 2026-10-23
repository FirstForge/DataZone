"""Run backend regression and real-account tests in disposable databases."""

import os, subprocess, sys, time, urllib.request
from pathlib import Path


def main():
    ROOT = Path(__file__).resolve().parent.parent
    PYTHON = (
        str(ROOT / ".venv/bin/python")
        if (ROOT / ".venv/bin/python").exists()
        else sys.executable
    )
    COMPOSE = ["docker", "compose", "-f", str(ROOT / "infra/test.compose.yaml")]
    env = os.environ.copy()
    data = ROOT / ".runtime/demo-test"
    data.mkdir(parents=True, exist_ok=True)
    from cryptography.fernet import Fernet

    key = data / "master.key"
    if not key.exists():
        key.write_bytes(Fernet.generate_key())
    key.chmod(0o600)
    env.update(
        DATAZONE_MODE="demo",
        DATAZONE_DATABASE_URL="mysql+pymysql://datazone:local-isolated-test-only@127.0.0.1:13307/datazone_demo_test?charset=utf8mb4",
        DATAZONE_NEO4J_URL="bolt://127.0.0.1:17688",
        NEO4J_PASSWORD="local-isolated-test-only",
        DATAZONE_DATA_DIR=str(data),
        DATAZONE_SECRET_BACKEND="encrypted",
        DATAZONE_MASTER_KEY_FILE=str(key),
        DATAZONE_PUBLIC_URL="http://127.0.0.1:15173",
        DATAZONE_EMBEDDED_WORKER="1",
    )

    def run(args, **kw):
        return subprocess.run(args, cwd=ROOT, env=env, check=True, **kw)

    api = None
    try:
        run(COMPOSE + ["up", "-d", "--wait", "--wait-timeout", "180"])
        run(
            COMPOSE
            + [
                "exec",
                "-T",
                "mysql",
                "sh",
                "-c",
                'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD"',
            ],
            input=b"CREATE DATABASE IF NOT EXISTS datazone_accounts_test; GRANT ALL ON datazone_accounts_test.* TO 'datazone'@'%'; CREATE DATABASE IF NOT EXISTS datazone_legacy_test; GRANT ALL ON datazone_legacy_test.* TO 'datazone'@'%';",
        )
        run([PYTHON, "-m", "backend.manage", "init"])
        api = subprocess.Popen(
            [
                PYTHON,
                "-m",
                "uvicorn",
                "backend.app:app",
                "--host",
                "127.0.0.1",
                "--port",
                "18765",
                "--no-access-log",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
        )
        for _ in range(90):
            if api.poll() is not None:
                raise RuntimeError("测试 API 未能启动")
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:18765/api/health", timeout=2
                ):
                    break
            except Exception:
                time.sleep(1)
        else:
            raise RuntimeError("测试 API 启动超时")
        tests = [
            str(x.relative_to(ROOT))
            for x in sorted((ROOT / "backend/tests").glob("test_*.py"))
            if x.name
            not in ("test_accounts.py", "test_encrypted_store.py", "test_upgrade.py")
        ]
        run([PYTHON, "-m", "pytest", *tests, "-q"])
        api.terminate()
        api.wait(15)
        api = None
        env.update(
            DATAZONE_MODE="development",
            DATAZONE_DATABASE_URL=env["DATAZONE_DATABASE_URL"].replace(
                "datazone_demo_test", "datazone_accounts_test"
            ),
            DATAZONE_DATA_DIR=str(ROOT / ".runtime/accounts-test"),
            DATAZONE_EMBEDDED_WORKER="0",
        )
        run([PYTHON, "-m", "backend.manage", "init"])
        run(
            [
                PYTHON,
                "-m",
                "pytest",
                "backend/tests/test_accounts.py",
                "backend/tests/test_encrypted_store.py",
                "-q",
            ]
        )
        if os.getenv("DATAZONE_UI_TESTS") == "1":
            env["DATAZONE_EMBEDDED_WORKER"] = "1"
            api = subprocess.Popen(
                [
                    PYTHON,
                    "-m",
                    "uvicorn",
                    "backend.app:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "18765",
                    "--no-access-log",
                ],
                cwd=ROOT,
                env=env,
                stdout=subprocess.DEVNULL,
            )
            run(["npm", "run", "test:e2e"])
            api.terminate()
            api.wait(15)
            api = None
        env.update(
            DATAZONE_DATABASE_URL=env["DATAZONE_DATABASE_URL"].replace(
                "datazone_accounts_test", "datazone_legacy_test"
            ),
            DATAZONE_DATA_DIR=str(ROOT / ".runtime/legacy-test"),
        )
        run([PYTHON, "-m", "pytest", "backend/tests/test_upgrade.py", "-q"])
    finally:
        if api:
            api.terminate()
            try:
                api.wait(15)
            except subprocess.TimeoutExpired:
                api.kill()
        subprocess.run(COMPOSE + ["down", "-v"], cwd=ROOT, check=False)


if __name__ == "__main__":
    main()
