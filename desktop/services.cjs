const fs = require("node:fs");
const path = require("node:path");
const { spawn } = require("node:child_process");
const os = require("node:os");
const root =
  process.env.DATAZONE_PROJECT_ROOT || require("./runtime.json").projectRoot;
async function isReady() {
  try {
    const r = await fetch("http://127.0.0.1:18765/api/health", {
      signal: AbortSignal.timeout(1800),
    });
    return r.ok;
  } catch {
    return false;
  }
}
async function ensureServices() {
  if (await isReady()) return;
  if (!fs.existsSync(path.join(root, ".venv/bin/python")))
    throw new Error("请先运行项目初始化脚本。");
  const logs = path.join(root, ".runtime");
  fs.mkdirSync(logs, { recursive: true });
  const log = fs.openSync(path.join(logs, "services.log"), "a");
  const docker = path.join(os.homedir(), ".docker/bin/docker");
  if (fs.existsSync(docker)) {
    await new Promise((resolve) => {
      const child = spawn(
        docker,
        [
          "compose",
          "--env-file",
          path.join(root, ".env"),
          "-f",
          path.join(root, "infra/compose.yaml"),
          "up",
          "-d",
          "--wait",
          "--wait-timeout",
          "180",
        ],
        { cwd: root, stdio: ["ignore", log, log] },
      );
      child.once("exit", resolve);
      child.once("error", resolve);
    });
  }
  if (fs.existsSync(docker))
    await new Promise((resolve) => {
      const copy = spawn(
        docker,
        [
          "cp",
          "datazone-mysql-1:/var/lib/mysql/ca.pem",
          path.join(logs, "mysql-ca.pem"),
        ],
        { stdio: ["ignore", log, log] },
      );
      copy.once("exit", resolve);
      copy.once("error", resolve);
    });
  const child = spawn(
    path.join(root, ".venv/bin/python"),
    [
      "-m",
      "uvicorn",
      "backend.app:app",
      "--host",
      "127.0.0.1",
      "--port",
      "18765",
    ],
    { cwd: root, detached: true, stdio: ["ignore", log, log] },
  );
  child.unref();
  fs.closeSync(log);
  for (let i = 0; i < 50; i++) {
    if (await isReady()) return;
    await new Promise((r) => setTimeout(r, 500));
  }
}
module.exports = { ensureServices };
