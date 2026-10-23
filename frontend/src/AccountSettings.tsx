import React, { useEffect, useState } from "react";
import { api } from "./api";
type Account = {
  id: number;
  username: string | null;
  name: string;
  active: boolean;
  instance_admin: boolean;
};
export default function AccountSettings({
  instanceAdmin,
  onSignedOut,
}: {
  instanceAdmin: boolean;
  onSignedOut: () => void;
}) {
  const [oldPassword, setOld] = useState(""),
    [next, setNext] = useState(""),
    [confirm, setConfirm] = useState("");
  const [accounts, setAccounts] = useState<Account[]>([]),
    [link, setLink] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  async function load() {
    try {
      setAccounts(await api<Account[]>("/admin/accounts"));
    } catch (e) {
      setMessage(String(e));
    }
  }
  useEffect(() => {
    if (instanceAdmin) void load();
  }, [instanceAdmin]);
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    setLink("");
    try {
      await action();
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "操作失败");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="account-settings">
      <h2>账号与安全</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void run(async () => {
            if (next !== confirm) throw new Error("两次输入的密码不一致");
            await api(
              "/auth/password",
              { old_password: oldPassword, new_password: next },
              "POST",
            );
            onSignedOut();
          });
        }}
      >
        <label>
          当前密码
          <input
            type="password"
            autoComplete="current-password"
            required
            value={oldPassword}
            onChange={(e) => setOld(e.target.value)}
          />
        </label>
        <label>
          新密码
          <input
            type="password"
            autoComplete="new-password"
            required
            minLength={12}
            maxLength={128}
            value={next}
            onChange={(e) => setNext(e.target.value)}
          />
        </label>
        <label>
          确认新密码
          <input
            type="password"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
        </label>
        <button disabled={busy}>修改密码并退出全部会话</button>
      </form>
      {instanceAdmin && (
        <>
          <h2>实例账号维护</h2>
          <p>此权限仅维护账号，不授予私人资料或会话的访问权。</p>
          {accounts.map((a) => (
            <div className="permission-row" key={a.id}>
              <span>
                {a.name} · {a.username || "等待旧账号认领"} ·{" "}
                {a.active ? "正常" : "停用"}
              </span>
              <div className="actions">
                {a.username && a.active && (
                  <button
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        const r = await api<{ url: string }>(
                          `/admin/accounts/${a.id}/reset-link`,
                          {},
                          "POST",
                        );
                        setLink(r.url);
                      })
                    }
                  >
                    生成重置链接
                  </button>
                )}
                {!a.instance_admin && (
                  <button
                    disabled={busy}
                    onClick={() => {
                      if (
                        window.confirm(
                          `确认${a.active ? "停用" : "启用"}账号 ${a.name}？`,
                        )
                      )
                        void run(async () => {
                          await api(
                            `/admin/accounts/${a.id}`,
                            { active: !a.active },
                            "PATCH",
                          );
                          await load();
                        });
                    }}
                  >
                    {a.active ? "停用" : "启用"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </>
      )}
      {link && (
        <label>
          一次性重置链接（30 分钟有效，请妥善交给本人）
          <input readOnly value={link} onFocus={(e) => e.target.select()} />
        </label>
      )}
      {message && <p role="alert">{message}</p>}
    </section>
  );
}
