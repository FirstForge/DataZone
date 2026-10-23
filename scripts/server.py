"""Self-hosting helper: generate config, validate, back up and restore a stopped instance."""

import argparse, hashlib, json, os, secrets, shutil, subprocess, tarfile, tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def private_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def read_env(path):
    # This file is generated as literal KEY=value pairs, never executed as shell code.
    result = {}
    for line in path.read_text().splitlines():
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            result[k] = v
    return result


def prepare(args):
    from base64 import urlsafe_b64encode

    key = ROOT / ".runtime/server-secrets/master.key"
    if args.env.exists() or key.exists():
        raise RuntimeError("配置或主密钥已存在；为避免覆盖，未做修改")
    from urllib.parse import urlsplit

    u = urlsplit(args.url)
    if (
        not u.hostname
        or u.username
        or u.password
        or u.query
        or u.fragment
        or u.path not in ("", "/")
    ):
        raise RuntimeError("请输入无路径和参数的服务器地址")
    local = u.hostname in ("localhost", "127.0.0.1")
    if u.scheme != "https" and not (local and u.scheme == "http"):
        raise RuntimeError("远程服务器必须使用 HTTPS")
    public = args.url.rstrip("/")
    values = dict(
        DATAZONE_PUBLIC_URL=public,
        DATAZONE_SITE_ADDRESS=(
            "http://" + u.hostname if u.scheme == "http" else u.hostname
        ),
        MYSQL_PASSWORD=secrets.token_hex(24),
        MYSQL_ROOT_PASSWORD=secrets.token_hex(24),
        NEO4J_PASSWORD=secrets.token_hex(24),
        DATAZONE_MASTER_KEY_PATH=str(key),
        DATAZONE_HTTP_PORT=str(u.port or 80) if u.scheme == "http" else "80",
        DATAZONE_HTTPS_PORT=str(u.port or 443) if u.scheme == "https" else "8443",
    )
    if not local and u.port not in (None, 443):
        raise RuntimeError("首版公开部署使用标准 HTTPS 443 端口")
    private_write(key, urlsafe_b64encode(secrets.token_bytes(32)))
    private_write(
        args.env, ("\n".join(k + "=" + v for k, v in values.items()) + "\n").encode()
    )
    print("配置已生成：" + str(args.env) + "；主密钥应单独安全备份：" + str(key))


def compose(args, *parts, **kwargs):
    cmd = [
        "docker",
        "compose",
        "--env-file",
        str(args.env),
        "-f",
        str(ROOT / "infra/server/compose.yaml"),
        *parts,
    ]
    return subprocess.run(cmd, cwd=ROOT, check=True, **kwargs)


def key_fingerprint(args):
    key = Path(read_env(args.env)["DATAZONE_MASTER_KEY_PATH"])
    return hashlib.sha256(key.read_bytes().strip()).hexdigest()


def quiesce(args):
    result = compose(
        args,
        "ps",
        "--status",
        "running",
        "--services",
        stdout=subprocess.PIPE,
        text=True,
    )
    running = result.stdout.split()
    for name in ("web", "worker", "api", "neo4j"):
        if name in running:
            compose(args, "stop", name)
    return running


def resume(args, running):
    services = [x for x in ("neo4j", "api", "worker", "web") if x in running]
    if services:
        compose(args, "start", *services)


def backup(args):
    target = args.path.resolve()
    if target.exists():
        raise RuntimeError("备份目标已存在，未覆盖")
    running = []
    with tempfile.TemporaryDirectory(prefix="datazone-backup-") as temp:
        temp = Path(temp)
        try:
            running = quiesce(args)
            with (temp / "mysql.sql").open("wb") as out:
                compose(
                    args,
                    "exec",
                    "-T",
                    "mysql",
                    "sh",
                    "-c",
                    'exec mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction --routines --triggers --set-gtid-purged=OFF --no-tablespaces datazone',
                    stdout=out,
                )
            with (temp / "app-data.tar").open("wb") as out:
                compose(
                    args,
                    "run",
                    "--rm",
                    "--no-deps",
                    "-T",
                    "--entrypoint",
                    "tar",
                    "api",
                    "-C",
                    "/data",
                    "-cf",
                    "-",
                    ".",
                    stdout=out,
                )
            with (temp / "graph-data.tar").open("wb") as out:
                compose(
                    args,
                    "run",
                    "--rm",
                    "--no-deps",
                    "-T",
                    "--entrypoint",
                    "tar",
                    "neo4j",
                    "-C",
                    "/data",
                    "-cf",
                    "-",
                    ".",
                    stdout=out,
                )
            shutil.copyfile(args.env, temp / "server.env")
            files = ["mysql.sql", "app-data.tar", "graph-data.tar", "server.env"]
            manifest = dict(
                format=1,
                created=datetime.now(timezone.utc).isoformat(),
                master_key_sha256=key_fingerprint(args),
                sha256={
                    name: hashlib.file_digest(
                        (temp / name).open("rb"), "sha256"
                    ).hexdigest()
                    for name in files
                },
            )
            (temp / "manifest.json").write_text(json.dumps(manifest, indent=2))
            target.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with (
                os.fdopen(fd, "wb") as stream,
                tarfile.open(fileobj=stream, mode="w:gz") as archive,
            ):
                for name in [*files, "manifest.json"]:
                    archive.add(temp / name, arcname=name)
        finally:
            resume(args, running)
    print(
        "备份完成："
        + str(target)
        + "；含资料及配置密码，请限制访问。主密钥未包含，必须单独保存。"
    )


def restore(args):
    # Unpack only known regular files and verify all hashes before stopping anything.
    with tempfile.TemporaryDirectory(prefix="datazone-restore-") as temp:
        temp = Path(temp)
        with tarfile.open(args.path, "r:gz") as archive:
            names = [
                "manifest.json",
                "mysql.sql",
                "app-data.tar",
                "graph-data.tar",
                "server.env",
            ]
            if sorted(archive.getnames()) != sorted(names):
                raise RuntimeError("备份文件列表无效")
            for name in names:
                member = archive.getmember(name)
                if not member.isfile():
                    raise RuntimeError("备份含有非普通文件")
                with (
                    archive.extractfile(member) as src,
                    (temp / name).open("wb") as dest,
                ):
                    shutil.copyfileobj(src, dest)
        manifest = json.loads((temp / "manifest.json").read_text())
        if manifest.get("format") != 1:
            raise RuntimeError("不支持的备份格式")
        for name in names[1:]:
            with (temp / name).open("rb") as f:
                actual = hashlib.file_digest(f, "sha256").hexdigest()
            if actual != manifest["sha256"].get(name):
                raise RuntimeError("备份校验失败：" + name)
        if key_fingerprint(args) != manifest["master_key_sha256"]:
            raise RuntimeError("主密钥与备份不匹配；未修改任何数据")
        # Reject traversal/symlink entries before passing nested archives to tar.
        for name in ("app-data.tar", "graph-data.tar"):
            with tarfile.open(temp / name) as archive:
                for entry in archive:
                    parts = Path(entry.name).parts
                    if (
                        entry.name.startswith("/")
                        or ".." in parts
                        or not (entry.isfile() or entry.isdir())
                    ):
                        raise RuntimeError("数据备份含有不安全路径或文件类型")
        if args.dry_run:
            print(
                "校验通过：备份完整、主密钥匹配。实际恢复会替换数据库、文件和图谱；当前未修改数据。"
            )
            return
        if not args.replace_existing:
            raise RuntimeError(
                "恢复会替换现有数据；请先完成演练并显式提供 --replace-existing"
            )
        running = quiesce(args)
        try:
            compose(
                args,
                "exec",
                "-T",
                "mysql",
                "sh",
                "-c",
                'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "DROP DATABASE IF EXISTS datazone; CREATE DATABASE datazone CHARACTER SET utf8mb4;"',
            )
            with (temp / "mysql.sql").open("rb") as stream:
                compose(
                    args,
                    "exec",
                    "-T",
                    "mysql",
                    "sh",
                    "-c",
                    'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" datazone',
                    stdin=stream,
                )
            for service, name in [("api", "app-data.tar"), ("neo4j", "graph-data.tar")]:
                # Quiesced, dedicated data volume; clear stale files before restoring snapshot.
                with (temp / name).open("rb") as stream:
                    compose(
                        args,
                        "run",
                        "--rm",
                        "--no-deps",
                        "-T",
                        "--entrypoint",
                        "sh",
                        service,
                        "-c",
                        "find /data -mindepth 1 -maxdepth 1 -exec rm -rf -- {} + && tar -C /data -xf -",
                        stdin=stream,
                    )
        except Exception:
            print(
                "恢复失败，业务服务保持停止。请检查错误并重新恢复完整备份；不要直接开启服务。"
            )
            raise
        else:
            resume(args, running)
    print(
        "恢复完成；目标服务器配置未被备份中的 server.env 覆盖，请核对公开地址和健康状态。"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", type=Path, default=ROOT / "infra/server/.env")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--url", default="http://localhost:8080")
    sub.add_parser("check")
    p = sub.add_parser("backup")
    p.add_argument("path", type=Path)
    p = sub.add_parser("restore")
    p.add_argument("path", type=Path)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--replace-existing", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args)
        elif args.command == "check":
            compose(args, "config", "--quiet")
            print("Compose 配置有效；此检查不代表已成功部署。")
        elif args.command == "backup":
            backup(args)
        elif args.command == "restore":
            restore(args)
    except Exception as e:
        parser.exit(1, "操作失败：" + str(e) + "\n")


if __name__ == "__main__":
    main()
