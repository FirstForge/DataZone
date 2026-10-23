import React, { useEffect, useState } from "react";
import { api, ApiError } from "./api";
type Member = {
  id: number;
  name: string;
  role: string;
  username?: string | null;
};
type Invite = { id: string; role: string; status: string; expires: string };
export default function TeamManagement({
  spaceId,
  role,
  kind,
  onChanged,
}: {
  spaceId: number;
  role: string;
  kind: string;
  onChanged: () => void;
}) {
  const [members, setMembers] = useState<Member[]>([]),
    [invites, setInvites] = useState<Invite[]>([]),
    [link, setLink] = useState(""),
    [name, setName] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    [inviteRole, setRole] = useState("reader");
  const owner = role === "owner" && kind === "enterprise";
  async function load() {
    if (!owner) return;
    const [m, i] = await Promise.all([
      api<Member[]>(`/spaces/${spaceId}/members`),
      api<Invite[]>(`/spaces/${spaceId}/invitations`),
    ]);
    setMembers(m);
    setInvites(i);
  }
  useEffect(() => {
    setLink("");
    setMessage("");
    setMembers([]);
    setInvites([]);
    void load().catch((e) => setMessage(String(e)));
  }, [spaceId, owner]);
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    setLink("");
    try {
      await action();
      onChanged();
      try {
        await load();
      } catch (e) {
        if (e instanceof ApiError && e.status === 403) {
          setMembers([]);
          setInvites([]);
        } else throw e;
      }
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "操作失败");
    } finally {
      setBusy(false);
    }
  }
  async function invite(claim?: number) {
    const r = await api<{ url: string }>(
      `/spaces/${spaceId}/invitations`,
      { role: inviteRole, claim_user_id: claim },
      "POST",
    );
    setLink(r.url);
  }
  return (
    <section className="account-settings">
      <h2>团队管理</h2>
      <p>当前按知识库分配访问权限。团队所有者管理成员，实例管理员维护账号。</p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void run(async () => {
            await api("/spaces", { name }, "POST");
            setName("");
            setMessage("团队已创建，重新连接空间后可选择。");
          });
        }}
      >
        <label>
          创建新团队
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={100}
          />
        </label>
        <button disabled={busy}>创建团队</button>
      </form>
      {owner && (
        <>
          <h3>邀请成员</h3>
          <div className="actions">
            <select
              aria-label="邀请角色"
              value={inviteRole}
              onChange={(e) => setRole(e.target.value)}
            >
              <option value="reader">查阅员</option>
              <option value="admin">管理员（可查看全部团队资料）</option>
            </select>
            <button disabled={busy} onClick={() => run(() => invite())}>
              生成邀请链接
            </button>
          </div>
          <p>邀请有效期为 24 小时；已有账号使用原密码接受邀请。</p>
          {members.map((m) => (
            <div className="permission-row" key={m.id}>
              <span>
                {m.name} ·{" "}
                {m.role === "owner"
                  ? "所有者"
                  : m.role === "admin"
                    ? "管理员"
                    : "查阅员"}
              </span>
              {m.role !== "owner" && (
                <div className="actions">
                  {!m.username && (
                    <button
                      disabled={busy}
                      onClick={() => run(() => invite(m.id))}
                    >
                      邀请认领旧账号
                    </button>
                  )}
                  <button
                    disabled={busy}
                    onClick={() => {
                      if (
                        window.confirm(
                          "确认修改成员角色？管理员可以查看全部团队资料。",
                        )
                      )
                        void run(async () => {
                          await api(
                            `/spaces/${spaceId}/members/${m.id}/role`,
                            { role: m.role === "admin" ? "reader" : "admin" },
                            "PATCH",
                          );
                        });
                    }}
                  >
                    设为{m.role === "admin" ? "查阅员" : "管理员"}
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => {
                      if (
                        window.confirm("确认转让所有权？转让后你将成为管理员。")
                      )
                        void run(async () => {
                          await api(
                            `/spaces/${spaceId}/owner/${m.id}`,
                            {},
                            "POST",
                          );
                        });
                    }}
                  >
                    转让所有权
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => {
                      if (
                        window.confirm(
                          `确认移除 ${m.name}？其团队访问权将立即撤销。`,
                        )
                      )
                        void run(async () => {
                          await api(
                            `/spaces/${spaceId}/members/${m.id}`,
                            undefined,
                            "DELETE",
                          );
                        });
                    }}
                  >
                    移除
                  </button>
                </div>
              )}
            </div>
          ))}
          <h3>邀请记录</h3>
          {invites.map((i) => (
            <div className="permission-row" key={i.id}>
              <span>
                {i.role === "admin" ? "管理员" : "查阅员"} ·{" "}
                {{
                  pending: "待接受",
                  used: "已接受",
                  expired: "已过期",
                  revoked: "已撤销",
                }[i.status] || i.status}{" "}
                · {new Date(i.expires).toLocaleString()}
              </span>
              {i.status === "pending" && (
                <button
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await api(
                        `/spaces/${spaceId}/invitations/${i.id}`,
                        undefined,
                        "DELETE",
                      );
                    })
                  }
                >
                  撤销
                </button>
              )}
            </div>
          ))}
        </>
      )}
      {link && (
        <label>
          一次性邀请链接（请妥善交给受邀人）
          <input readOnly value={link} onFocus={(e) => e.target.select()} />
        </label>
      )}
      {message && <p role="status">{message}</p>}
    </section>
  );
}
