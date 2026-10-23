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
    username?: string;
    instance_admin?: boolean;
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
  demo?: boolean;
};
export const API = "/api";
let requestGeneration = 0;
export function invalidateRequests() {
  requestGeneration += 1;
}
export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}
export async function api<T>(
  path: string,
  body?: unknown,
  method = "GET",
): Promise<T> {
  const generation = requestGeneration;
  const res = await fetch(API + path, {
    method,
    credentials: "same-origin",
    headers: {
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
  if (generation !== requestGeneration)
    throw new ApiError("登录状态已改变，请重试", 401);
  if (!res.ok) {
    if (
      res.status === 401 &&
      !path.startsWith("/auth/") &&
      path !== "/bootstrap"
    ) {
      invalidateRequests();
      window.dispatchEvent(new Event("datazone-session-expired"));
    }
    let msg = "请求失败";
    try {
      const err = await res.json();
      msg = typeof err.detail === "string" ? err.detail : "请检查输入内容";
    } catch {}
    throw new ApiError(msg, res.status);
  }
  const result = await res.json();
  if (generation !== requestGeneration)
    throw new ApiError("登录状态已改变，请重试", 401);
  return result;
}
export async function demoLogin(id: number) {
  await api("/auth/demo", { user_id: id }, "POST");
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
