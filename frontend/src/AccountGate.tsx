import React, { useEffect, useState } from "react";
import { api, demoLogin } from "./api";
import { Mark } from "./ui";

type Status = { initialized: boolean; legacy: boolean; demo: boolean };
export default function AccountGate({
  onReady,
  connectionError = "",
}: {
  onReady: () => void;
  connectionError?: string;
}) {
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [forgot, setForgot] = useState(false);
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [setupKey, setSetupKey] = useState("");
  const [teamName, setTeamName] = useState("");
  const fragment = new URLSearchParams(location.hash.slice(1));
  const invite = fragment.get("invite");
  const reset = fragment.get("reset");
  const setup = status && !status.initialized && !status.legacy && !status.demo;
  async function load() {
    setError("");
    try {
      setStatus(await api<Status>("/auth/status"));
    } catch (e) {
      setError(e instanceof Error ? e.message : "无法连接服务器");
    }
  }
  useEffect(() => {
    void load();
  }, []);
  function complete() {
    history.replaceState(null, "", location.pathname + location.search);
    setPassword("");
    setConfirm("");
    onReady();
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if ((setup || reset) && password !== confirm)
        throw new Error("两次输入的密码不一致");
      if (setup)
        await api(
          "/auth/setup",
          {
            username,
            password,
            name,
            setup_key: setupKey,
            team_name: teamName,
          },
          "POST",
        );
      else if (reset) {
        await api("/auth/password/reset", { token: reset, password }, "POST");
        history.replaceState(null, "", location.pathname);
        setPassword("");
        setConfirm("");
        setError("密码已重置，请使用新密码登录");
        return;
      } else if (invite)
        await api(
          "/auth/invitations/accept",
          { token: invite, username, password, name },
          "POST",
        );
      else await api("/auth/login", { username, password }, "POST");
      complete();
    } catch (e) {
      setError(e instanceof Error ? e.message : "操作失败");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="account-screen">
      <section className="account-panel">
        <Mark size={58} />
        <p className="account-eyebrow">让知识，彼此连接。</p>
        <h1>
          {setup
            ? "创建你的知识空间"
            : invite
              ? "接受团队邀请"
              : reset
                ? "设置新密码"
                : forgot
                  ? "找回账号访问权"
                  : "欢迎回到 DataZone"}
        </h1>
        <p className="muted">{location.host || "连接团队的知识与资料"}</p>
        {!status && (
          <button onClick={load} disabled={busy}>
            重新连接服务器
          </button>
        )}
        {status?.legacy ? (
          <div role="alert">
            <p>检测到旧版演示资料，需要管理员先备份并转换账号。</p>
            <p>请在服务器运行账号迁移预检查，资料不会被自动删除。</p>
          </div>
        ) : forgot ? (
          <>
            <p>
              请联系实例管理员获取一次性密码重置链接。第一阶段无需邮件服务。
            </p>
            <p>实例管理员可在服务器使用维护命令恢复自己的账号。</p>
            <button onClick={() => setForgot(false)}>返回登录</button>
          </>
        ) : (
          status && (
            <form onSubmit={submit}>
              {setup && (
                <label>
                  初始化密钥
                  <input
                    required
                    type="password"
                    aria-label="初始化密钥"
                    value={setupKey}
                    onChange={(e) => setSetupKey(e.target.value)}
                    autoComplete="off"
                  />
                  <small>从服务器的 setup-key 文件读取，仅首次安装使用。</small>
                </label>
              )}
              {!reset && (
                <label>
                  用户名
                  <input
                    required
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    autoComplete="username"
                    maxLength={64}
                  />
                </label>
              )}
              {(setup || invite) && (
                <label>
                  显示名称
                  <input
                    required={!!setup}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    maxLength={60}
                    autoComplete="name"
                  />
                </label>
              )}
              <label>
                {reset ? "新密码" : "密码"}
                <input
                  required
                  type="password"
                  aria-label={reset ? "新密码" : "密码"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete={
                    setup || invite || reset
                      ? "new-password"
                      : "current-password"
                  }
                  minLength={setup || reset ? 12 : 1}
                  maxLength={128}
                />
                {(setup || invite || reset) && (
                  <small>
                    {invite
                      ? "新账号设置至少 12 位密码；已有账号使用当前密码。"
                      : "至少 12 个字符，建议使用密码管理器。"}
                  </small>
                )}
              </label>
              {(setup || reset) && (
                <label>
                  再次输入密码
                  <input
                    required
                    type="password"
                    value={confirm}
                    onChange={(e) => setConfirm(e.target.value)}
                    autoComplete="new-password"
                  />
                </label>
              )}
              {setup && (
                <label>
                  团队名称（可选）
                  <input
                    value={teamName}
                    onChange={(e) => setTeamName(e.target.value)}
                    maxLength={100}
                  />
                </label>
              )}
              <button className="primary" disabled={busy}>
                {busy
                  ? "正在处理…"
                  : setup
                    ? "创建管理员与空间"
                    : invite
                      ? "接受邀请"
                      : reset
                        ? "保存新密码"
                        : "登录"}
              </button>
              {!setup && !invite && !reset && (
                <button type="button" onClick={() => setForgot(true)}>
                  忘记密码？
                </button>
              )}
            </form>
          )
        )}
        {status?.demo && (
          <div className="demo-accounts">
            <p>独立演示环境</p>
            {[1, 2].map((id) => (
              <button
                key={id}
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  try {
                    await demoLogin(id);
                    complete();
                  } catch (e) {
                    setError(String(e));
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                {id === 1 ? "体验管理员" : "体验查阅员"}
              </button>
            ))}
          </div>
        )}
        {(error || connectionError) && (
          <p className="account-error" role="alert">
            {error || connectionError}
          </p>
        )}
      </section>
    </main>
  );
}
