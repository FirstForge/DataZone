export type Space = { id: number; name: string; kind: string; role: string };
export type Library = {
  id: number;
  name: string;
  description: string;
  count: number;
};
export type Doc = {
  id: string;
  title: string;
  library_id: number;
  status: string;
  kind: string;
  has_original?: boolean;
  source_url: string;
  created: string;
  error: string;
  can_download: boolean;
  uploader: string;
  characters: number;
  content?: string;
};
export type Chat = {
  id: string;
  title: string;
  library_id: number | null;
  pinned?: boolean;
  archived?: boolean;
};
export type Citation = {
  id: string;
  title: string;
  source_url: string;
  kind?: "web";
};
export type Message = {
  id: string;
  role: string;
  content: string;
  citations: Citation[];
  mode: string;
  model_label?: string;
  restricted: boolean;
};
export type Thread = Chat & { messages: Message[] };
export type Overview = {
  libraries: Library[];
  documents: Doc[];
  chats: Chat[];
  pending: number;
  model?: import("./ModelSettings").ModelStatus;
};
export type Bootstrap = {
  user: {
    id: number;
    name: string;
    plan: string;
    settings: {
      theme?: string;
      notifications?: boolean;
      send_shortcut?: "enter" | "mod_enter";
      default_scope?: "current" | "global";
      restore_session?: boolean;
    };
  };
  spaces: Space[];
  model_configured: boolean;
};
export const API =
  location.protocol === "file:" ? "http://127.0.0.1:18765/api" : "/api";
export async function api<T>(
  path: string,
  body?: unknown,
  method = "GET",
): Promise<T> {
  const token = localStorage.getItem("datazone-session");
  const res = await fetch(API + path, {
    method,
    headers: {
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
    },
    body:
      body === undefined
        ? undefined
        : body instanceof FormData
          ? body
          : JSON.stringify(body),
  });
  if (!res.ok) {
    let msg = "请求失败";
    try {
      const err = await res.json();
      msg = typeof err.detail === "string" ? err.detail : "请检查输入内容";
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}
export async function login(id: number) {
  const r = await api<{ token: string }>("/auth/demo", { user_id: id }, "POST");
  localStorage.setItem("datazone-session", r.token);
}
export const statusName: Record<string, string> = {
  pending: "待审核",
  queued: "排队中",
  processing: "整理中",
  ready: "已就绪",
  failed: "处理失败",
  rejected: "已拒绝",
  approved: "已通过",
  revoked: "已撤销",
};
